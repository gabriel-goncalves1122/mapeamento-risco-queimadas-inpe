"""
Extrator de focos de calor da Camada Bronze via repositório aberto do INPE (`InpeQueimadasExtractor`).

Consome os arquivos CSV públicos disponibilizados pelo Dataserver CGIP/COIDS do
Programa Queimadas (INPE), suportando frequências quase tempo-real (10min),
diária e mensal com download em streaming atômico e injeção de dependência (SRP / DIP).
"""
from __future__ import annotations

import datetime
import json
import logging
from pathlib import Path
from typing import Any

import requests

from src.core.config.constants import INPE_DIR
from src.core.contracts.contracts import ExecutablePipelineStep

logger = logging.getLogger(__name__)

# Base oficial do servidor de dados abertos do Programa Queimadas (INPE/COIDS)
URL_BASE_INPE = "https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv"


def gerar_competencias_mensais(
    inicio_ym: str = "202401",
    fim_ym: str | None = None,
) -> list[str]:
    """
    Gera a sequência ordenada de competências `YYYYMM` entre `inicio_ym` e `fim_ym`.

    Função pura (Functional Core): sem I/O nem dependência de estado externo.
    """
    ano_ini, mes_ini = int(inicio_ym[:4]), int(inicio_ym[4:6])
    if fim_ym is None:
        hoje = datetime.date.today()
        ano_fim, mes_fim = hoje.year, hoje.month
    else:
        ano_fim, mes_fim = int(fim_ym[:4]), int(fim_ym[4:6])

    if (ano_ini, mes_ini) > (ano_fim, mes_fim):
        return []

    competencias: list[str] = []
    ano, mes = ano_ini, mes_ini
    while (ano, mes) <= (ano_fim, mes_fim):
        competencias.append(f"{ano:04d}{mes:02d}")
        mes += 1
        if mes > 12:
            mes = 1
            ano += 1
    return competencias


class InpeQueimadasExtractor(ExecutablePipelineStep[Path]):
    """
    Extrator orientado a objetos para ingestão de focos de queimada do INPE.

    Aplica escrita em arquivo temporário com `replace` atômico para blindar o
    pipeline contra leituras de arquivos incompletos caso a conexão caia.
    """

    def __init__(
        self,
        output_dir: str | Path = INPE_DIR,
        modo: str = "diario",
        data_ref: str | None = None,
        satelite_filtro: str | None = None,
        url_base: str = URL_BASE_INPE,
        timeout_s: float = 30.0,
        chunk_size: int = 65536,
        http_client: Any | None = None,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.modo = modo.lower().strip()
        self.data_ref = data_ref
        self.satelite_filtro = satelite_filtro
        self.url_base = url_base.rstrip("/")
        self.timeout_s = timeout_s
        self.chunk_size = chunk_size
        self._http_client = http_client or requests

    def resolver_nome_arquivo(self) -> str:
        """Determina o nome padronizado do arquivo no servidor INPE conforme o modo e data."""
        hoje = datetime.date.today()

        if self.modo == "diario":
            # Padrão: focos_diario_br_YYYYMMDD.csv
            data_str = self.data_ref or hoje.strftime("%Y%m%d")
            return f"focos_diario_br_{data_str}.csv"
        elif self.modo == "mensal":
            # Padrão: focos_mensal_br_YYYYMM.csv
            data_str = self.data_ref or hoje.strftime("%Y%m")
            return f"focos_mensal_br_{data_str}.csv"
        elif self.modo == "10min":
            # Padrão: focos_10min_YYYYMMDD_HHMM.csv
            data_str = self.data_ref or datetime.datetime.now().strftime("%Y%m%d_%H00")
            return f"focos_10min_{data_str}.csv"
        elif self.modo == "periodo":
            data_str = self.data_ref or "202401"
            return f"focos_mensal_br_{data_str}.csv"
        else:
            raise ValueError(
                f"Modo de extração não suportado: '{self.modo}'. Use 'diario', 'mensal', '10min' ou 'periodo'."
            )

    def construir_url(self) -> str:
        """Monta a URL completa do arquivo no Dataserver do INPE."""
        nome_arquivo = self.resolver_nome_arquivo()
        if self.modo == "diario":
            return f"{self.url_base}/diario/Brasil/{nome_arquivo}"
        elif self.modo == "mensal":
            return f"{self.url_base}/mensal/Brasil/{nome_arquivo}"
        else:
            return f"{self.url_base}/10min/{nome_arquivo}"

    def _registrar_proveniencia(self, registro: dict[str, Any]) -> None:
        """Registra metadados de ingestão em modo append-only no arquivo `proveniencia.jsonl`."""
        prov_path = self.output_dir / "proveniencia.jsonl"
        with open(prov_path, "a", encoding="utf-8") as fp:
            fp.write(json.dumps(registro, ensure_ascii=False) + "\n")

    def _baixar_arquivo(self, url: str, nome_arquivo: str) -> Path:
        """Executa o download em streaming com escrita atômica (.tmp -> replace)."""
        destino = self.output_dir / nome_arquivo
        destino_tmp = self.output_dir / f"{nome_arquivo}.tmp"

        logger.info("Baixando focos do INPE [%s] via URL: %s", self.modo, url)

        resp = self._http_client.get(url, stream=True, timeout=self.timeout_s)
        if resp.status_code != 200:
            msg = f"Falha ao baixar dados do INPE. HTTP {resp.status_code} na URL: {url}"
            logger.error(msg)
            raise RuntimeError(msg)

        bytes_gravados = 0
        with open(destino_tmp, "wb") as fp:
            if hasattr(resp, "iter_content"):
                for chunk in resp.iter_content(chunk_size=self.chunk_size):
                    if chunk:
                        fp.write(chunk)
                        bytes_gravados += len(chunk)
            else:
                conteudo = resp.content if hasattr(resp, "content") else resp.text.encode("utf-8")
                fp.write(conteudo)
                bytes_gravados = len(conteudo)

        destino_tmp.replace(destino)
        self._registrar_proveniencia(
            {
                "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "fonte": "INPE_COIDS",
                "modo": self.modo,
                "url": url,
                "arquivo": nome_arquivo,
                "bytes": bytes_gravados,
            }
        )
        logger.info("Download concluído: %s (%d bytes).", destino.name, bytes_gravados)
        return destino

    def extrair_periodo(
        self,
        inicio_ym: str = "202401",
        fim_ym: str | None = None,
        pular_existentes: bool = True,
    ) -> list[Path]:
        """
        Baixa os arquivos mensais (`focos_mensal_br_YYYYMM.csv`) de `inicio_ym` até `fim_ym`.

        Meses passados já presentes em disco são preservados quando `pular_existentes=True`;
        o mês corrente é sempre atualizado para refletir os focos mais recentes.
        """
        self.output_dir.mkdir(parents=True, exist_ok=True)
        mes_corrente = datetime.date.today().strftime("%Y%m")
        arquivos: list[Path] = []

        for ym in gerar_competencias_mensais(inicio_ym, fim_ym):
            nome_arquivo = f"focos_mensal_br_{ym}.csv"
            destino = self.output_dir / nome_arquivo
            if pular_existentes and ym < mes_corrente and destino.exists():
                logger.info("Competência %s já existe em disco; pulando download.", ym)
                arquivos.append(destino)
                continue

            url = f"{self.url_base}/mensal/Brasil/{nome_arquivo}"
            arquivos.append(self._baixar_arquivo(url, nome_arquivo))

        return arquivos

    def _run(self, *args: Any, **kwargs: Any) -> Path | list[Path]:
        """Executa o download em streaming com escrita em arquivo atômico."""
        self.output_dir.mkdir(parents=True, exist_ok=True)

        if self.modo == "periodo":
            return self.extrair_periodo(
                inicio_ym=self.data_ref or "202401",
                fim_ym=kwargs.get("fim_ym"),
                pular_existentes=kwargs.get("pular_existentes", True),
            )

        return self._baixar_arquivo(self.construir_url(), self.resolver_nome_arquivo())
