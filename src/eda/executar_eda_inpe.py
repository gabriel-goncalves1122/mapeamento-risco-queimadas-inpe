"""
Script procedural de execução da Análise Exploratória de Dados (EDA) do INPE (2024–2026).

Uso:
    uv run python -m src.eda.executar_eda_inpe
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import polars as pl

from src.core.config.constants import INPE_DIR, RESULTS_DIR
from src.core.config.logging_config import configurar_logging
from src.eda.inpe_eda_core import (
    distribuicao_satelites,
    normalizar_colunas_inpe,
    ranking_biomas,
    ranking_estados,
    resumo_qualidade_inpe,
    serie_temporal_mensal,
    top_dias_criticos,
)

logger = logging.getLogger(__name__)


def executar_eda(
    inpe_dir: Path = INPE_DIR,
    output_dir: Path = RESULTS_DIR / "eda_inpe",
) -> Path:
    """Executa todas as pesquisas exploratórias sobre os CSVs mensais do INPE."""
    padrao = str(inpe_dir / "focos_mensal_br_*.csv")
    arquivos = sorted(inpe_dir.glob("focos_mensal_br_*.csv"))
    if not arquivos:
        raise FileNotFoundError(f"Nenhum arquivo 'focos_mensal_br_*.csv' encontrado em {inpe_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Lendo %d arquivos mensais do INPE via Polars LazyFrame...", len(arquivos))

    lf = normalizar_colunas_inpe(pl.scan_csv(padrao, infer_schema_length=0, encoding="utf8-lossy"))

    qualidade = resumo_qualidade_inpe(lf)
    (output_dir / "qualidade_inpe.json").write_text(
        json.dumps(qualidade, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    df_mensal = serie_temporal_mensal(lf)
    df_mensal.write_csv(output_dir / "serie_mensal.csv")

    df_biomas = ranking_biomas(lf)
    df_biomas.write_csv(output_dir / "ranking_biomas.csv")

    df_estados = ranking_estados(lf)
    df_estados.write_csv(output_dir / "ranking_estados.csv")

    df_satelites = distribuicao_satelites(lf)
    df_satelites.write_csv(output_dir / "distribuicao_satelites.csv")

    df_dias = top_dias_criticos(lf)
    df_dias.write_csv(output_dir / "top_dias_criticos.csv")

    logger.info("EDA concluída! Total de focos: %s", f"{qualidade['total_registros']:,}")
    logger.info("Resultados salvos em: %s", output_dir)
    return output_dir


if __name__ == "__main__":
    configurar_logging()
    executar_eda()
