"""
Núcleo Funcional (Functional Core) para Análise Exploratória de Dados (EDA) do INPE.

Todas as funções operam sobre `pl.LazyFrame` de forma pura, sem estado e vetorizada,
permitindo analisar milhões de registros dos CSVs mensais do INPE em segundos.
"""
from __future__ import annotations

from typing import Any

import polars as pl

from src.core.config.constants import (
    BRAZIL_LAT_MAX,
    BRAZIL_LAT_MIN,
    BRAZIL_LON_MAX,
    BRAZIL_LON_MIN,
)

COLUNAS_CRITICAS = ("DataHora", "Latitude", "Longitude", "FRP", "RiscoFogo", "Bioma", "Estado")

ALIASES_INPE: dict[str, str] = {
    "data_hora_gmt": "DataHora",
    "lat": "Latitude",
    "lon": "Longitude",
    "frp": "FRP",
    "risco_fogo": "RiscoFogo",
    "bioma": "Bioma",
    "estado": "Estado",
    "satelite": "Satelite",
}


def normalizar_colunas_inpe(lf: pl.LazyFrame) -> pl.LazyFrame:
    """Padroniza nomes de colunas dos CSVs mensais/diários do INPE para o schema canônico."""
    nomes = set(lf.collect_schema().names())
    renomear = {orig: dest for orig, dest in ALIASES_INPE.items() if orig in nomes and dest not in nomes}
    return lf.rename(renomear) if renomear else lf


def _col_float(nome: str) -> pl.Expr:
    return pl.col(nome).cast(pl.Utf8).str.strip_chars().str.replace(",", ".").cast(pl.Float64, strict=False)


def _frp_valido() -> pl.Expr:
    frp = _col_float("FRP")
    return pl.when(frp.is_not_null() & (frp > -900.0)).then(frp).otherwise(None)


def _risco_valido() -> pl.Expr:
    risco = _col_float("RiscoFogo")
    return pl.when(risco.is_not_null() & (risco > -900.0)).then(risco).otherwise(None)


def resumo_qualidade_inpe(lf: pl.LazyFrame) -> dict[str, Any]:
    """Calcula completude, sentinelas (<= -900) e coordenadas fora da bounding box do Brasil."""
    lat = _col_float("Latitude")
    lon = _col_float("Longitude")
    frp = _col_float("FRP")
    risco = _col_float("RiscoFogo")

    agg_exprs: list[pl.Expr] = [pl.len().alias("total_registros")]
    for col in COLUNAS_CRITICAS:
        agg_exprs.append(
            (pl.col(col).is_null() | (pl.col(col).cast(pl.Utf8).str.strip_chars() == "")).sum().alias(f"nulos_{col}")
        )

    agg_exprs.extend(
        [
            (frp <= -900.0).sum().alias("sentinelas_frp"),
            (risco <= -900.0).sum().alias("sentinelas_risco_fogo"),
            (
                lat.is_null()
                | lon.is_null()
                | ~lat.is_between(BRAZIL_LAT_MIN, BRAZIL_LAT_MAX)
                | ~lon.is_between(BRAZIL_LON_MIN, BRAZIL_LON_MAX)
                | ((lat == 0.0) & (lon == 0.0))
            )
            .sum()
            .alias("coordenadas_invalidas_brasil"),
        ]
    )

    row = lf.select(agg_exprs).collect().to_dicts()[0]
    return {k: int(v) for k, v in row.items()}


def serie_temporal_mensal(lf: pl.LazyFrame) -> pl.DataFrame:
    """Agrega volume de focos, FRP e RiscoFogo médio por mês (`YYYY-MM`)."""
    return (
        lf.with_columns(
            pl.col("DataHora").cast(pl.Utf8).str.slice(0, 7).alias("ano_mes"),
            _frp_valido().alias("frp_num"),
            _risco_valido().alias("risco_num"),
        )
        .filter(pl.col("ano_mes").is_not_null() & (pl.col("ano_mes").str.len_chars() == 7))
        .group_by("ano_mes")
        .agg(
            pl.len().alias("total_focos"),
            pl.col("frp_num").sum().round(2).alias("soma_frp"),
            pl.col("frp_num").mean().round(2).alias("media_frp"),
            pl.col("frp_num").max().round(2).alias("max_frp"),
            pl.col("risco_num").mean().round(4).alias("media_risco_fogo"),
        )
        .sort("ano_mes")
        .collect()
    )


def ranking_biomas(lf: pl.LazyFrame) -> pl.DataFrame:
    """Agrega focos e energia radiativa por Bioma."""
    return (
        lf.with_columns(
            pl.col("Bioma").cast(pl.Utf8).str.strip_chars().fill_null("NAO INFORMADO").alias("bioma"),
            _frp_valido().alias("frp_num"),
        )
        .group_by("bioma")
        .agg(
            pl.len().alias("total_focos"),
            pl.col("frp_num").sum().round(2).alias("soma_frp"),
            pl.col("frp_num").mean().round(2).alias("media_frp"),
        )
        .sort("total_focos", descending=True)
        .collect()
    )


def ranking_estados(lf: pl.LazyFrame, top_n: int = 27) -> pl.DataFrame:
    """Agrega focos e energia radiativa por Estado."""
    return (
        lf.with_columns(
            pl.col("Estado").cast(pl.Utf8).str.strip_chars().fill_null("NAO INFORMADO").alias("estado"),
            _frp_valido().alias("frp_num"),
        )
        .group_by("estado")
        .agg(
            pl.len().alias("total_focos"),
            pl.col("frp_num").sum().round(2).alias("soma_frp"),
            pl.col("frp_num").mean().round(2).alias("media_frp"),
        )
        .sort("total_focos", descending=True)
        .head(top_n)
        .collect()
    )


def distribuicao_satelites(lf: pl.LazyFrame) -> pl.DataFrame:
    """Calcula participação de cada satélite/sensor no volume total de focos."""
    return (
        lf.with_columns(
            pl.col("Satelite").cast(pl.Utf8).str.strip_chars().fill_null("NAO INFORMADO").alias("satelite"),
        )
        .group_by("satelite")
        .agg(pl.len().alias("total_focos"))
        .sort("total_focos", descending=True)
        .collect()
    )


def top_dias_criticos(lf: pl.LazyFrame, top_n: int = 15) -> pl.DataFrame:
    """Retorna os dias (`YYYY-MM-DD`) com maior número de focos no período."""
    return (
        lf.with_columns(
            pl.col("DataHora").cast(pl.Utf8).str.slice(0, 10).alias("data_dia"),
            _frp_valido().alias("frp_num"),
        )
        .filter(pl.col("data_dia").is_not_null() & (pl.col("data_dia").str.len_chars() == 10))
        .group_by("data_dia")
        .agg(
            pl.len().alias("total_focos"),
            pl.col("frp_num").sum().round(2).alias("soma_frp"),
            pl.col("frp_num").max().round(2).alias("max_frp"),
        )
        .sort("total_focos", descending=True)
        .head(top_n)
        .collect()
    )
