"""
Extrator de dados meteorológicos e de vento em grade contínua via NASA POWER API (`NasaPowerVentosExtractor`).

Consome o endpoint público horário (`power.larc.nasa.gov/api/temporal/hourly/point`) sem
necessidade de chave/token, obtendo velocidade do vento a 10m (`WS10M`), direção do vento
a 10m (`WD10M`), umidade relativa a 2m (`RH2M`) e temperatura a 2m (`T2M`).

Ideal para cobrir lacunas espaciais de estações de superfície e validar séries históricas
(MERRA-2 / GEOS-IT desde 1981 até Near Real Time).
"""
from __future__ import annotations

import datetime
import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import polars as pl
import requests

from src.core.config.constants import NASA_POWER_DIR, PRATA_DIR
from src.core.contracts.contracts import ExecutablePipelineStep

logger = logging.getLogger(__name__)

URL_NASA_POWER_HOURLY = "https://power.larc.nasa.gov/api/temporal/hourly/point"
DEFAULT_PARAMETERS: tuple[str, ...] = ("WS10M", "WD10M", "RH2M", "T2M")
DEFAULT_FOCOS_PARQUET = PRATA_DIR / "focos" / "fato_inpe_focos.parquet"


@dataclass(frozen=True)
class PontoColeta:
    """Contrato imutável de coordenada geográfica para consulta pontual na NASA POWER."""

    codigo: str
    latitude: float
    longitude: float


# Pontos de referência cobrindo os principais biomas e corredores de fogo no Brasil
PONTOS_PADRAO_BRASIL: tuple[PontoColeta, ...] = (
    PontoColeta("pantanal_corumba", -19.009, -57.653),
    PontoColeta("amazonia_porto_velho", -8.761, -63.904),
    PontoColeta("cerrado_palmas", -10.184, -48.334),
    PontoColeta("caatinga_petrolina", -9.389, -40.503),
    PontoColeta("mata_atlantica_itajuba", -22.426, -45.453),
    PontoColeta("pampa_uruguaiana", -29.755, -57.088),
)


def montar_params_nasa_power(
    ponto: PontoColeta,
    data_inicio: str,
    data_fim: str,
    parameters: Sequence[str] = DEFAULT_PARAMETERS,
    community: str = "AG",
    response_format: str = "JSON",
) -> dict[str, Any]:
    """
    Constrói o dicionário determinístico de query parameters da NASA POWER API.

    Função pura (Functional Core): sem efeitos colaterais.
    """
    return {
        "parameters": ",".join(parameters),
        "community": community,
        "longitude": ponto.longitude,
        "latitude": ponto.latitude,
        "start": data_inicio,
        "end": data_fim,
        "format": response_format,
    }


def resolver_nome_arquivo_nasa_power(codigo: str, data_inicio: str, data_fim: str) -> str:
    """Padroniza o nome do artefato Bronze para um ponto e janela temporal."""
    codigo_limpo = codigo.strip().lower().replace(" ", "_")
    return f"nasa_power_{codigo_limpo}_{data_inicio}_{data_fim}.json"


def extrair_pontos_grade_queimadas(
    parquet_path: str | Path = DEFAULT_FOCOS_PARQUET,
    limite_pontos: int | None = 20,
) -> list[PontoColeta]:
    """
    Deriva células únicas da grade NASA POWER (0.5° × 0.625°) a partir dos focos de queimadas.

    Função pura (Polars lazy): quantiza coordenadas para o centro de cada célula da grade
    e ordena pela maior concentração de focos para priorizar corredores críticos.
    """
    caminho = Path(parquet_path)
    if not caminho.exists():
        logger.warning("Parquet de focos não encontrado em %s; usando pontos padrão.", caminho)
        return list(PONTOS_PADRAO_BRASIL)

    schema_cols = set(pl.scan_parquet(caminho).collect_schema().names())
    col_lat = "Latitude" if "Latitude" in schema_cols else "latitude"
    col_lon = "Longitude" if "Longitude" in schema_cols else "longitude"

    lf = (
        pl.scan_parquet(caminho)
        .select([pl.col(col_lat).alias("latitude"), pl.col(col_lon).alias("longitude")])
        .drop_nulls()
        .with_columns(
            ((pl.col("latitude") / 0.5).round(0) * 0.5).round(3).alias("lat_grid"),
            ((pl.col("longitude") / 0.625).round(0) * 0.625).round(3).alias("lon_grid"),
        )
        .group_by(["lat_grid", "lon_grid"])
        .agg(pl.len().alias("total_focos"))
        .sort("total_focos", descending=True)
    )
    if limite_pontos is not None:
        lf = lf.limit(limite_pontos)

    df_grade = lf.collect()
    return [
        PontoColeta(
            codigo=f"grid_{row['lat_grid']:+.3f}_{row['lon_grid']:+.3f}".replace("+", "p").replace("-", "m"),
            latitude=float(row["lat_grid"]),
            longitude=float(row["lon_grid"]),
        )
        for row in df_grade.iter_rows(named=True)
    ]


class NasaPowerVentosExtractor(ExecutablePipelineStep[list[Path]]):
    """Extrator independente para séries horárias de vento da NASA POWER API."""

    def __init__(
        self,
        pontos: Sequence[PontoColeta] | None = None,
        parquet_focos_path: str | Path = DEFAULT_FOCOS_PARQUET,
        limite_pontos: int | None = 20,
        data_inicio: str = "20240101",
        data_fim: str | None = None,
        parameters: Sequence[str] = DEFAULT_PARAMETERS,
        output_dir: str | Path = NASA_POWER_DIR,
        url_base: str = URL_NASA_POWER_HOURLY,
        pular_existentes: bool = True,
        rate_limit_s: float = 0.5,
        timeout_s: float = 30.0,
        http_client: Any | None = None,
    ) -> None:
        self.pontos = (
            list(pontos)
            if pontos is not None
            else extrair_pontos_grade_queimadas(parquet_focos_path, limite_pontos=limite_pontos)
        )
        self.data_inicio = data_inicio
        self.data_fim = data_fim or (datetime.date.today() - datetime.timedelta(days=3)).strftime("%Y%m%d")
        self.parameters = tuple(parameters)
        self.output_dir = Path(output_dir)
        self.url_base = url_base
        self.pular_existentes = pular_existentes
        self.rate_limit_s = rate_limit_s
        self.timeout_s = timeout_s
        self._http_client = http_client or requests

    def _registrar_proveniencia(self, payload: dict[str, Any]) -> None:
        """Registra histórico append-only da extração na Bronze em `proveniencia.jsonl`."""
        proveniencia_path = self.output_dir / "proveniencia.jsonl"
        registro = {
            **payload,
            "extraido_em": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        with open(proveniencia_path, "a", encoding="utf-8") as fp:
            fp.write(json.dumps(registro, ensure_ascii=False) + "\n")

    def extrair_ponto(self, ponto: PontoColeta) -> Path:
        """Baixa e persiste atomicamente o JSON horário da NASA POWER para um ponto."""
        nome_arquivo = resolver_nome_arquivo_nasa_power(ponto.codigo, self.data_inicio, self.data_fim)
        destino = self.output_dir / nome_arquivo

        if self.pular_existentes and destino.exists():
            logger.info("NASA POWER %s já existe em disco; pulando download.", nome_arquivo)
            return destino

        params = montar_params_nasa_power(
            ponto=ponto,
            data_inicio=self.data_inicio,
            data_fim=self.data_fim,
            parameters=self.parameters,
        )
        logger.info("Consultando NASA POWER (%s): lat=%.3f, lon=%.3f [%s..%s]",
                    ponto.codigo, ponto.latitude, ponto.longitude, self.data_inicio, self.data_fim)

        response = self._http_client.get(self.url_base, params=params, timeout=self.timeout_s)
        response.raise_for_status()
        conteudo = response.text

        tmp_path = destino.with_suffix(".json.tmp")
        try:
            tmp_path.write_text(conteudo, encoding="utf-8")
            tmp_path.replace(destino)
        except Exception:
            if tmp_path.exists():
                tmp_path.unlink()
            raise

        self._registrar_proveniencia(
            {
                "fonte": "nasa_power_hourly",
                "codigo_ponto": ponto.codigo,
                "latitude": ponto.latitude,
                "longitude": ponto.longitude,
                "data_inicio": self.data_inicio,
                "data_fim": self.data_fim,
                "arquivo": destino.name,
                "bytes": len(conteudo.encode("utf-8")),
            }
        )
        logger.info("Download NASA POWER concluído: %s.", destino.name)
        return destino

    def _run(self, *args: Any, **kwargs: Any) -> list[Path]:
        """Executa a extração independente para todos os pontos configurados."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        arquivos: list[Path] = []

        for idx, ponto in enumerate(self.pontos):
            arquivos.append(self.extrair_ponto(ponto))
            if self.rate_limit_s > 0 and idx < len(self.pontos) - 1:
                time.sleep(self.rate_limit_s)

        return arquivos


if __name__ == "__main__":
    from src.core.config.logging_config import configurar_logging

    configurar_logging()
    NasaPowerVentosExtractor().execute()
