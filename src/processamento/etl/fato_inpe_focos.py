"""
Pipeline Prata de limpeza e padronização da fato de focos do INPE (`FatoInpeFocosETL`).

Lê os CSVs mensais brutos da Bronze (`data/bronze/inpe/focos_mensal_br_*.csv`) via
Polars (`LazyFrame` colunar em Rust, sem criação de objetos Python por linha),
padroniza o schema para o formato canônico, trata sentinelas (`<= -900`), descarta
coordenadas fora do Brasil e grava em Apache Parquet (`data/silver/focos/fato_inpe_focos.parquet`).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import polars as pl

from src.core.config.constants import (
    BRAZIL_LAT_MAX,
    BRAZIL_LAT_MIN,
    BRAZIL_LON_MAX,
    BRAZIL_LON_MIN,
    INPE_DIR,
    SILVER_DIR,
)
from src.core.config.logging_config import configurar_logging
from src.core.contracts.contracts import ExecutablePipelineStep

logger = logging.getLogger(__name__)

ALIASES_INPE_PRATA: dict[str, str] = {
    "data_hora_gmt": "DataHora",
    "lat": "Latitude",
    "lon": "Longitude",
    "frp": "FRP",
    "risco_fogo": "RiscoFogo",
    "numero_dias_sem_chuva": "DiaSemChuva",
    "precipitacao": "Precipitacao",
    "satelite": "Satelite",
    "municipio": "Municipio",
    "estado": "Estado",
    "pais": "Pais",
    "bioma": "Bioma",
}

COLUNAS_NUMERICAS = ("Latitude", "Longitude", "FRP", "RiscoFogo", "DiaSemChuva", "Precipitacao")
COLUNAS_TEXTO = ("Satelite", "Municipio", "Estado", "Pais", "Bioma")


def _to_float_sem_sentinela(col: str, tratar_sentinela: bool = True) -> pl.Expr:
    expr = pl.col(col).cast(pl.Utf8).str.strip_chars().str.replace(",", ".").cast(pl.Float64, strict=False)
    if tratar_sentinela:
        return pl.when(expr.is_not_null() & (expr > -900.0)).then(expr).otherwise(None).alias(col)
    return expr.alias(col)


def limpar_focos_inpe_lazy(lf: pl.LazyFrame) -> pl.LazyFrame:
    """
    Função pura (Núcleo Funcional) de higienização colunar dos focos do INPE.

    - Padroniza nomes de colunas para o schema canônico (`DataHora`, `Latitude`, ...).
    - Converte métricas numéricas e transforma sentinelas (`<= -900`) em `null`.
    - Filtra coordenadas válidas dentro da bounding box do Brasil e != `(0, 0)`.
    """
    nomes = set(lf.collect_schema().names())
    renomear = {orig: dest for orig, dest in ALIASES_INPE_PRATA.items() if orig in nomes and dest not in nomes}
    if renomear:
        lf = lf.rename(renomear)

    exprs_num = [
        _to_float_sem_sentinela("Latitude", tratar_sentinela=False),
        _to_float_sem_sentinela("Longitude", tratar_sentinela=False),
        _to_float_sem_sentinela("FRP", tratar_sentinela=True),
        _to_float_sem_sentinela("RiscoFogo", tratar_sentinela=True),
        _to_float_sem_sentinela("DiaSemChuva", tratar_sentinela=True),
        _to_float_sem_sentinela("Precipitacao", tratar_sentinela=True),
    ]
    exprs_txt = [
        pl.col(c).cast(pl.Utf8).str.strip_chars().fill_null("NAO INFORMADO").alias(c)
        for c in COLUNAS_TEXTO
    ]

    return (
        lf.with_columns(
            pl.col("DataHora").cast(pl.Utf8).str.strip_chars().alias("DataHora"),
            *exprs_num,
            *exprs_txt,
        )
        .filter(
            pl.col("DataHora").is_not_null()
            & (pl.col("DataHora") != "")
            & pl.col("Latitude").is_not_null()
            & pl.col("Longitude").is_not_null()
            & pl.col("Latitude").is_between(BRAZIL_LAT_MIN, BRAZIL_LAT_MAX)
            & pl.col("Longitude").is_between(BRAZIL_LON_MIN, BRAZIL_LON_MAX)
            & ~((pl.col("Latitude") == 0.0) & (pl.col("Longitude") == 0.0))
        )
        .select(["DataHora", *COLUNAS_TEXTO, *COLUNAS_NUMERICAS])
    )


class FatoInpeFocosETL(ExecutablePipelineStep[Path]):
    """Casca OO para geração do Parquet `fato_inpe_focos.parquet`."""

    def __init__(
        self,
        input_dir: str | Path = INPE_DIR,
        output_path: str | Path | None = None,
        pattern: str = "focos_mensal_br_*.csv",
    ) -> None:
        self.input_dir = Path(input_dir)
        self.output_path = Path(output_path) if output_path else (Path(SILVER_DIR) / "focos" / "fato_inpe_focos.parquet")
        self.pattern = pattern

    def _run(self, *args: Any, **kwargs: Any) -> Path:
        arquivos = sorted(self.input_dir.glob(self.pattern))
        if not arquivos:
            raise FileNotFoundError(f"Nenhum arquivo '{self.pattern}' encontrado em {self.input_dir}")

        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.output_path.with_suffix(".parquet.tmp")

        lf_bruto = pl.scan_csv(
            str(self.input_dir / self.pattern),
            infer_schema_length=0,
            encoding="utf8-lossy",
        )
        lf_limpo = limpar_focos_inpe_lazy(lf_bruto)
        lf_limpo.sink_parquet(tmp_path, compression="snappy")
        tmp_path.replace(self.output_path)

        total_limpo = pl.scan_parquet(self.output_path).select(pl.len()).collect().item()
        logger.info(
            "Parquet fato_inpe_focos gerado com %s focos válidos em %s.",
            f"{total_limpo:,}",
            self.output_path,
        )
        return self.output_path


def executar() -> Path:
    """Ponto de entrada CLI."""
    return FatoInpeFocosETL().execute()


if __name__ == "__main__":
    configurar_logging()
    executar()
