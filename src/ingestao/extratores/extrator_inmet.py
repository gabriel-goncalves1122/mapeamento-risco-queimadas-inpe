"""
Extrator de dados meteorológicos e de vento da Camada Bronze via INMET (`InmetVentosExtractor`).

Consome:
1. O catálogo público de estações automáticas (`apitempo.inmet.gov.br/estacoes/T`);
2. Os pacotes históricos anuais horários em ZIP/CSV (`portal.inmet.gov.br/uploads/dadoshistoricos/{YYYY}.zip`),
   que contêm velocidade (`VEN_VEL`), rajada (`VEN_RAJ`) e direção (`VEN_DIR`) sem token ou CAPTCHA.

Aplica download em streaming com escrita atômica (`.tmp` -> `.replace()`),
injeção de `http_client` (DIP) para testes unitários e log append-only em `proveniencia.jsonl`.
"""
from __future__ import annotations

import datetime
import json
import logging
import time
from pathlib import Path
from typing import Any

import requests

from src.core.config.constants import INMET_DIR
from src.core.contracts.contracts import ExecutablePipelineStep

logger = logging.getLogger(__name__)

URL_ESTACOES_INMET = "https://apitempo.inmet.gov.br/estacoes/T"
URL_HISTORICO_INMET_BASE = "https://portal.inmet.gov.br/uploads/dadoshistoricos"

# Firewall do INMET realiza TCP reset para clientes sem User-Agent de navegador.
DEFAULT_INMET_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def gerar_anos_inmet(ano_inicio: int = 2024, ano_fim: int | None = None) -> list[int]:
    """
    Gera a sequência ordenada de anos `[ano_inicio, ..., ano_fim]` para extração no INMET.

    Função pura (Functional Core): sem I/O nem dependência de estado externo.
    """
    fim = datetime.date.today().year if ano_fim is None else ano_fim
    if ano_inicio > fim:
        return []
    return list(range(ano_inicio, fim + 1))


class InmetVentosExtractor(ExecutablePipelineStep[list[Path]]):
    """Extrator independente para séries horárias anuais e catálogo de estações do INMET."""

    def __init__(
        self,
        output_dir: str | Path = INMET_DIR,
        ano_inicio: int = 2024,
        ano_fim: int | None = None,
        baixar_estacoes: bool = True,
        pular_existentes: bool = True,
        atualizar_ano_corrente: bool = True,
        url_estacoes: str = URL_ESTACOES_INMET,
        url_historico_base: str = URL_HISTORICO_INMET_BASE,
        timeout_s: float = 60.0,
        chunk_size: int = 65536,
        http_client: Any | None = None,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.ano_inicio = ano_inicio
        self.ano_fim = ano_fim
        self.baixar_estacoes = baixar_estacoes
        self.pular_existentes = pular_existentes
        self.atualizar_ano_corrente = atualizar_ano_corrente
        self.url_estacoes = url_estacoes
        self.url_historico_base = url_historico_base.rstrip("/")
        self.timeout_s = timeout_s
        self.chunk_size = chunk_size
        self._http_client = http_client or requests

    def _registrar_proveniencia(self, payload: dict[str, Any]) -> None:
        """Registra metadados append-only de cada artefato baixado na Bronze."""
        proveniencia_path = self.output_dir / "proveniencia.jsonl"
        registro = {
            **payload,
            "extraido_em": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        with open(proveniencia_path, "a", encoding="utf-8") as fp:
            fp.write(json.dumps(registro, ensure_ascii=False) + "\n")

    def _baixar_stream_atomico(self, url: str, destino: Path, fonte: str, max_tentativas: int = 3) -> Path:
        """Executa download HTTP em streaming com arquivo temporário, retentativas e replace atômico."""
        tmp_path = destino.with_suffix(destino.suffix + ".tmp")
        bytes_gravados = 0

        for tentativa in range(1, max_tentativas + 1):
            bytes_gravados = 0
            try:
                logger.info("Baixando %s -> %s (tentativa %d/%d)", url, destino.name, tentativa, max_tentativas)
                response = self._http_client.get(
                    url,
                    headers=DEFAULT_INMET_HEADERS,
                    stream=True,
                    timeout=self.timeout_s,
                )
                response.raise_for_status()

                with open(tmp_path, "wb") as fp:
                    for chunk in response.iter_content(chunk_size=self.chunk_size):
                        if chunk:
                            fp.write(chunk)
                            bytes_gravados += len(chunk)
                tmp_path.replace(destino)
                break
            except (requests.RequestException, OSError) as exc:
                if tmp_path.exists():
                    tmp_path.unlink()
                if tentativa >= max_tentativas:
                    raise
                espera_s = 2.0 * tentativa
                logger.warning("Falha no download de %s (%s). Tentando novamente em %.1fs...", destino.name, exc, espera_s)
                time.sleep(espera_s)

        self._registrar_proveniencia(
            {
                "fonte": fonte,
                "url": url,
                "arquivo": destino.name,
                "bytes": bytes_gravados,
            }
        )
        logger.info("Download concluído: %s (%d bytes).", destino.name, bytes_gravados)
        return destino

    def extrair_estacoes(self) -> Path:
        """Baixa o catálogo oficial de estações automáticas do INMET em JSON."""
        destino = self.output_dir / "estacoes_automaticas.json"
        return self._baixar_stream_atomico(
            url=self.url_estacoes,
            destino=destino,
            fonte="inmet_estacoes_automaticas",
        )

    def _run(self, *args: Any, **kwargs: Any) -> list[Path]:
        """Executa a extração independente de estações e pacotes anuais do INMET."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        arquivos: list[Path] = []

        if self.baixar_estacoes:
            arquivos.append(self.extrair_estacoes())

        ano_corrente = datetime.date.today().year
        for ano in gerar_anos_inmet(self.ano_inicio, self.ano_fim):
            nome_arquivo = f"inmet_dados_historicos_{ano}.zip"
            destino = self.output_dir / nome_arquivo

            deve_pular = (
                self.pular_existentes
                and destino.exists()
                and (ano < ano_corrente or not self.atualizar_ano_corrente)
            )
            if deve_pular:
                logger.info("Pacote INMET %d já existe em disco; pulando download.", ano)
                arquivos.append(destino)
                continue

            url = f"{self.url_historico_base}/{ano}.zip"
            arquivos.append(self._baixar_stream_atomico(url, destino, f"inmet_historico_{ano}"))

        return arquivos


if __name__ == "__main__":
    from src.core.config.logging_config import configurar_logging

    configurar_logging()
    InmetVentosExtractor().execute()
