"""
ETL da Camada Prata para séries horárias de vento da NASA POWER API.

Consolida os arquivos `data/bronze/nasa_power/nasa_power_*.json` em
`data/prata/clima/fato_vento_nasa_power.parquet` com schema padronizado e
conversão física de direção do vento (*from* -> *downwind*).
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import polars as pl

from src.core.config.constants import CLIMA_PRATA_DIR, NASA_POWER_DIR
from src.core.contracts.contracts import ExecutablePipelineStep

logger = logging.getLogger(__name__)


def limpar_json_nasa_power(payload: dict[str, Any], codigo_ponto: str) -> pl.DataFrame:
    """
    Converte e limpa um payload JSON horário da NASA POWER em DataFrame Polars (Functional Core).
    """
    coords = payload.get("geometry", {}).get("coordinates", [None, None])
    lon = float(coords[0]) if len(coords) >= 2 and coords[0] is not None else None
    lat = float(coords[1]) if len(coords) >= 2 and coords[1] is not None else None

    params = payload.get("properties", {}).get("parameter", {})
    ws10m: dict[str, float] = params.get("WS10M", {})
    wd10m: dict[str, float] = params.get("WD10M", {})
    rh2m: dict[str, float] = params.get("RH2M", {})
    t2m: dict[str, float] = params.get("T2M", {})

    chaves = sorted(ws10m.keys())
    if not chaves:
        return pl.DataFrame(
            schema={
                "codigo_ponto": pl.Utf8,
                "latitude": pl.Float64,
                "longitude": pl.Float64,
                "data_hora_utc": pl.Datetime("us", "UTC"),
                "vento_velocidade_ms": pl.Float64,
                "vento_velocidade_kmh": pl.Float64,
                "vento_direcao_origem_graus": pl.Float64,
                "vento_direcao_propagacao_graus": pl.Float64,
                "umidade_relativa_pct": pl.Float64,
                "temperatura_c": pl.Float64,
            }
        )

    df = pl.DataFrame(
        {
            "codigo_ponto": [codigo_ponto] * len(chaves),
            "latitude": [lat] * len(chaves),
            "longitude": [lon] * len(chaves),
            "chave_hora": chaves,
            "vento_velocidade_ms": [ws10m.get(k) for k in chaves],
            "vento_direcao_origem_graus": [wd10m.get(k) for k in chaves],
            "umidade_relativa_pct": [rh2m.get(k) for k in chaves],
            "temperatura_c": [t2m.get(k) for k in chaves],
        }
    )

    def _tratar_sentinela(col_name: str) -> pl.Expr:
        c = pl.col(col_name).cast(pl.Float64, strict=False)
        return pl.when(c <= -900.0).then(None).otherwise(c).alias(col_name)

    return (
        df.with_columns(
            pl.concat_str([pl.col("chave_hora"), pl.lit("00")], separator="")
            .str.to_datetime("%Y%m%d%H%M", strict=False)
            .dt.replace_time_zone("UTC")
            .alias("data_hora_utc"),
            _tratar_sentinela("vento_velocidade_ms"),
            _tratar_sentinela("vento_direcao_origem_graus"),
            _tratar_sentinela("umidade_relativa_pct"),
            _tratar_sentinela("temperatura_c"),
        )
        .drop("chave_hora")
        .filter(pl.col("data_hora_utc").is_not_null() & pl.col("vento_velocidade_ms").is_not_null())
        .with_columns(
            (pl.col("vento_velocidade_ms") * 3.6).round(3).alias("vento_velocidade_kmh"),
            pl.when(
                pl.col("vento_direcao_origem_graus").is_not_null()
                & (pl.col("vento_direcao_origem_graus") >= 0.0)
                & (pl.col("vento_direcao_origem_graus") <= 360.0)
            )
            .then((pl.col("vento_direcao_origem_graus") + 180.0) % 360.0)
            .otherwise(None)
            .alias("vento_direcao_propagacao_graus"),
        )
        .select(
            "codigo_ponto",
            "latitude",
            "longitude",
            "data_hora_utc",
            "vento_velocidade_ms",
            "vento_velocidade_kmh",
            "vento_direcao_origem_graus",
            "vento_direcao_propagacao_graus",
            "umidade_relativa_pct",
            "temperatura_c",
        )
    )


class FatoVentoNasaPowerETL(ExecutablePipelineStep[Path]):
    """Orquestrador da limpeza Silver da NASA POWER."""

    def __init__(
        self,
        bronze_dir: str | Path = NASA_POWER_DIR,
        clima_dir: str | Path = CLIMA_PRATA_DIR,
    ) -> None:
        self.bronze_dir = Path(bronze_dir)
        self.clima_dir = Path(clima_dir)

    def _run(self, *args: Any, **kwargs: Any) -> Path:
        self.clima_dir.mkdir(parents=True, exist_ok=True)
        arquivos = sorted(self.bronze_dir.glob("nasa_power_*.json"))
        frames: list[pl.DataFrame] = []

        for arq in arquivos:
            payload = json.loads(arq.read_text(encoding="utf-8"))
            partes = arq.stem.replace("nasa_power_", "").rsplit("_", 2)
            codigo = partes[0] if partes else arq.stem
            df_parte = limpar_json_nasa_power(payload, codigo_ponto=codigo)
            if df_parte.height > 0:
                frames.append(df_parte)

        df_fato = pl.concat(frames, how="vertical") if frames else limpar_json_nasa_power({}, "EMPTY")
        out_path = self.clima_dir / "fato_vento_nasa_power.parquet"
        tmp_path = out_path.with_suffix(".parquet.tmp")
        df_fato.write_parquet(tmp_path)
        tmp_path.replace(out_path)
        logger.info(
            "Fato vento NASA POWER salvo: %s (%d arquivos, %d registros).",
            out_path.name,
            len(arquivos),
            df_fato.height,
        )
        return out_path


if __name__ == "__main__":
    from src.core.config.logging_config import configurar_logging

    configurar_logging()
    FatoVentoNasaPowerETL().execute()
