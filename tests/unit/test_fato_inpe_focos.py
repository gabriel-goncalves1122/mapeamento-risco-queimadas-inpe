"""
Testes unitários para o ETL da fato de focos do INPE (`fato_inpe_focos.py`).
"""
from __future__ import annotations

from pathlib import Path

import polars as pl

from src.processamento.etl.fato_inpe_focos import (
    FatoInpeFocosETL,
    limpar_focos_inpe_lazy,
)


def test_limpar_focos_inpe_lazy_normaliza_colunas_e_filtra_invalidos() -> None:
    lf = pl.DataFrame(
        {
            "data_hora_gmt": ["2024-08-15 12:00:00", "2024-08-15 13:00:00", "2024-08-15 14:00:00"],
            "lat": [" -22.4", "0.0", "50.0"],
            "lon": [" -45.4", "0.0", "-45.0"],
            "frp": ["42.5", "10.0", "10.0"],
            "risco_fogo": ["-999", "0.5", "0.5"],
            "numero_dias_sem_chuva": ["12", "5", "5"],
            "precipitacao": ["0.0", "1.0", "1.0"],
            "satelite": ["AQUA_M-T", "NOAA-20", "GOES-16"],
            "municipio": ["Itajubá", "Teste", "Fora"],
            "estado": ["MG", "MG", "XX"],
            "pais": ["Brasil", "Brasil", "Brasil"],
            "bioma": ["Mata Atlântica", "Cerrado", "Outro"],
        }
    ).lazy()

    df = limpar_focos_inpe_lazy(lf).collect()
    assert len(df) == 1
    assert df["DataHora"][0] == "2024-08-15 12:00:00"
    assert df["RiscoFogo"][0] is None
    assert df["FRP"][0] == 42.5


def test_fato_inpe_focos_etl_gera_parquet(tmp_path: Path) -> None:
    inpe_dir = tmp_path / "bronze_inpe"
    inpe_dir.mkdir()
    (inpe_dir / "focos_mensal_br_202401.csv").write_text(
        "data_hora_gmt,lat,lon,frp,risco_fogo,numero_dias_sem_chuva,precipitacao,satelite,municipio,estado,pais,bioma\n"
        "2024-01-10 10:00:00,-22.4,-45.4,30.0,0.8,5,0.0,AQUA_M-T,Itajuba,MG,Brasil,Mata Atlantica\n",
        encoding="utf-8",
    )

    out_parquet = tmp_path / "prata" / "fato_inpe_focos.parquet"
    res = FatoInpeFocosETL(input_dir=inpe_dir, output_path=out_parquet).execute()

    assert res.exists()
    df = pl.read_parquet(res)
    assert len(df) == 1
    assert df["Estado"][0] == "MG"
