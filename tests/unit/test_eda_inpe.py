"""
Testes unitários em memória para o módulo de EDA do INPE (`src/eda/inpe_eda_core.py`).
"""
from __future__ import annotations

import polars as pl

from src.eda.inpe_eda_core import (
    distribuicao_satelites,
    ranking_biomas,
    ranking_estados,
    resumo_qualidade_inpe,
    serie_temporal_mensal,
    top_dias_criticos,
)


def _lf_sintetico() -> pl.LazyFrame:
    return pl.DataFrame(
        {
            "DataHora": [
                "2024-08-15 12:00:00",
                "2024-08-15 14:00:00",
                "2025-09-10 10:00:00",
                "2025-09-10 11:00:00",
            ],
            "Latitude": ["-22.4", "-10.0", "0.0", "-15.5"],
            "Longitude": ["-45.4", "-55.0", "0.0", "-47.8"],
            "FRP": ["50.5", "-999", "20.0", "100.0"],
            "RiscoFogo": ["0.9", "0.5", "-999", "0.8"],
            "Bioma": ["Mata Atlantica", "Amazonia", "Cerrado", "Cerrado"],
            "Estado": ["MG", "MT", "GO", "DF"],
            "Satelite": ["AQUA_M-T", "NOAA-20", "GOES-16", "AQUA_M-T"],
        }
    ).lazy()


def test_resumo_qualidade_inpe_detecta_sentinelas_e_coords_invalidas() -> None:
    res = resumo_qualidade_inpe(_lf_sintetico())
    assert res["total_registros"] == 4
    assert res["sentinelas_frp"] == 1
    assert res["sentinelas_risco_fogo"] == 1
    assert res["coordenadas_invalidas_brasil"] == 1


def test_agregacoes_eda_inpe() -> None:
    lf = _lf_sintetico()

    mensal = serie_temporal_mensal(lf)
    assert mensal["ano_mes"].to_list() == ["2024-08", "2025-09"]
    assert mensal["total_focos"].to_list() == [2, 2]

    biomas = ranking_biomas(lf)
    assert biomas.row(0, named=True)["bioma"] == "Cerrado"

    estados = ranking_estados(lf)
    assert len(estados) == 4

    sats = distribuicao_satelites(lf)
    assert sats.row(0, named=True)["satelite"] == "AQUA_M-T"

    dias = top_dias_criticos(lf, top_n=2)
    assert len(dias) == 2
