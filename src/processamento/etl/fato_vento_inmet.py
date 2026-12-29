"""
ETL da Camada Prata para dados meteorológicos e de vento do INMET.

Gera:
- `data/prata/dimensoes/dim_estacoes_inmet.parquet`: catálogo limpo das estações automáticas.
- `data/prata/clima/fato_vento_inmet.parquet`: séries horárias de vento, rajada, umidade e
  temperatura extraídas dos pacotes históricos anuais (`inmet_dados_historicos_*.zip`).
"""
from __future__ import annotations

import io
import json
import logging
import unicodedata
import zipfile
from pathlib import Path
from typing import Any

import polars as pl

from src.core.config.constants import CLIMA_PRATA_DIR, DIMENSOES_DIR, INMET_DIR
from src.core.contracts.contracts import ExecutablePipelineStep

logger = logging.getLogger(__name__)


def limpar_estacoes_inmet(registros: list[dict[str, Any]]) -> pl.DataFrame:
    """Padroniza o catálogo JSON de estações automáticas do INMET (Functional Core)."""
    if not registros:
        return pl.DataFrame(
            schema={
                "codigo_estacao": pl.Utf8,
                "uf": pl.Utf8,
                "nome_estacao": pl.Utf8,
                "latitude": pl.Float64,
                "longitude": pl.Float64,
                "altitude_m": pl.Float64,
                "situacao": pl.Utf8,
            }
        )

    colunas_alvo = ("CD_ESTACAO", "SG_ESTADO", "DC_NOME", "VL_LATITUDE", "VL_LONGITUDE", "VL_ALTITUDE", "CD_SITUACAO")
    df = pl.DataFrame([{k: r.get(k) for k in colunas_alvo} for r in registros], infer_schema_length=None)
    return (
        df.select(
            pl.col("CD_ESTACAO").cast(pl.Utf8).str.strip_chars().alias("codigo_estacao"),
            pl.col("SG_ESTADO").cast(pl.Utf8).str.strip_chars().alias("uf"),
            pl.col("DC_NOME").cast(pl.Utf8).str.strip_chars().alias("nome_estacao"),
            pl.col("VL_LATITUDE").cast(pl.Utf8).str.replace(",", ".").cast(pl.Float64, strict=False).alias("latitude"),
            pl.col("VL_LONGITUDE").cast(pl.Utf8).str.replace(",", ".").cast(pl.Float64, strict=False).alias("longitude"),
            pl.col("VL_ALTITUDE").cast(pl.Utf8).str.replace(",", ".").cast(pl.Float64, strict=False).alias("altitude_m"),
            pl.col("CD_SITUACAO").cast(pl.Utf8).str.strip_chars().alias("situacao"),
        )
        .filter(pl.col("codigo_estacao").is_not_null() & pl.col("latitude").is_not_null() & pl.col("longitude").is_not_null())
        .unique(subset=["codigo_estacao"], keep="first")
    )


def _normalizar_texto(texto: str) -> str:
    """Remove acentos e converte para maiúsculas para matching robusto de cabeçalhos."""
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).upper()


def _resolver_coluna(colunas: list[str], prefixo: str) -> str | None:
    """Encontra a primeira coluna cujo nome contém o prefixo normalizado (sem acentos)."""
    alvo = _normalizar_texto(prefixo)
    for col in colunas:
        if alvo in _normalizar_texto(col):
            return col
    return None


def limpar_csv_inmet(conteudo_bytes: bytes, codigo_estacao: str) -> pl.DataFrame:
    """
    Limpa um CSV horário individual do INMET em Polars vetorizado (Functional Core).

    Trata encoding `latin1`, separador `;`, 8 linhas de metadados, vírgula decimal
    e converte direção meteorológica (*from*) para direção de propagação (*downwind*).
    """
    texto = conteudo_bytes.decode("latin1", errors="replace")
    df = pl.read_csv(
        io.StringIO(texto),
        separator=";",
        skip_rows=8,
        infer_schema_length=0,
        truncate_ragged_lines=True,
    )
    cols = df.columns
    col_data = cols[0]
    col_hora = cols[1]
    col_vel = _resolver_coluna(cols, "VENTO, VELOCIDADE HORARIA")
    col_raj = _resolver_coluna(cols, "VENTO, RAJADA MAXIMA")
    col_dir = _resolver_coluna(cols, "VENTO, DIRECAO HORARIA")
    col_umid = _resolver_coluna(cols, "UMIDADE RELATIVA DO AR, HORARIA")
    col_temp = _resolver_coluna(cols, "TEMPERATURA DO AR - BULBO SECO")

    def _num(col_name: str | None, alias: str) -> pl.Expr:
        if col_name is None:
            return pl.lit(None, dtype=pl.Float64).alias(alias)
        expr = (
            pl.col(col_name)
            .cast(pl.Utf8)
            .str.strip_chars()
            .str.replace(",", ".")
            .cast(pl.Float64, strict=False)
        )
        return pl.when(expr <= -9000.0).then(None).otherwise(expr).alias(alias)

    df_limpo = (
        df.select(
            pl.lit(codigo_estacao).alias("codigo_estacao"),
            pl.concat_str([pl.col(col_data).str.strip_chars(), pl.lit(" "), pl.col(col_hora).str.slice(0, 4)], separator="")
            .str.to_datetime("%Y/%m/%d %H%M", strict=False)
            .dt.replace_time_zone("UTC")
            .alias("data_hora_utc"),
            _num(col_vel, "vento_velocidade_ms"),
            _num(col_raj, "vento_rajada_ms"),
            _num(col_dir, "vento_direcao_origem_graus"),
            _num(col_umid, "umidade_relativa_pct"),
            _num(col_temp, "temperatura_c"),
        )
        .filter(
            pl.col("data_hora_utc").is_not_null()
            & pl.col("vento_velocidade_ms").is_not_null()
            & (pl.col("vento_velocidade_ms") >= 0.0)
            & (pl.col("vento_velocidade_ms") <= 100.0)
        )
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
    )
    return df_limpo


def _extrair_codigo_estacao_nome_arquivo(nome_arquivo: str) -> str:
    """Extrai o código da estação (ex.: `A001`) do padrão `INMET_REG_UF_COD_...CSV`."""
    partes = Path(nome_arquivo).name.split("_")
    return partes[3] if len(partes) > 3 else Path(nome_arquivo).stem


class FatoVentoInmetETL(ExecutablePipelineStep[tuple[Path, Path]]):
    """Orquestrador da limpeza Silver do INMET (estacões + séries horárias)."""

    def __init__(
        self,
        bronze_dir: str | Path = INMET_DIR,
        dim_dir: str | Path = DIMENSOES_DIR,
        clima_dir: str | Path = CLIMA_PRATA_DIR,
    ) -> None:
        self.bronze_dir = Path(bronze_dir)
        self.dim_dir = Path(dim_dir)
        self.clima_dir = Path(clima_dir)

    def _run(self, *args: Any, **kwargs: Any) -> tuple[Path, Path]:
        self.dim_dir.mkdir(parents=True, exist_ok=True)
        self.clima_dir.mkdir(parents=True, exist_ok=True)

        estacoes_json = self.bronze_dir / "estacoes_automaticas.json"
        registros_est = json.loads(estacoes_json.read_text(encoding="utf-8")) if estacoes_json.exists() else []
        df_estacoes = limpar_estacoes_inmet(registros_est)
        out_dim = self.dim_dir / "dim_estacoes_inmet.parquet"
        tmp_dim = out_dim.with_suffix(".parquet.tmp")
        df_estacoes.write_parquet(tmp_dim)
        tmp_dim.replace(out_dim)
        logger.info("Dimensão INMET salva: %s (%d estações).", out_dim.name, df_estacoes.height)

        frames: list[pl.DataFrame] = []
        zips = sorted(self.bronze_dir.glob("inmet_dados_historicos_*.zip"))
        for zp in zips:
            with zipfile.ZipFile(zp) as zf:
                csvs = [n for n in zf.namelist() if n.lower().endswith(".csv")]
                for nome_csv in csvs:
                    cod = _extrair_codigo_estacao_nome_arquivo(nome_csv)
                    with zf.open(nome_csv) as fp:
                        df_parte = limpar_csv_inmet(fp.read(), codigo_estacao=cod)
                        if df_parte.height > 0:
                            frames.append(df_parte)
            logger.info("Processado pacote %s (%d CSVs).", zp.name, len(csvs))

        df_fato = pl.concat(frames, how="vertical") if frames else limpar_csv_inmet(b"", "EMPTY")
        out_fato = self.clima_dir / "fato_vento_inmet.parquet"
        tmp_fato = out_fato.with_suffix(".parquet.tmp")
        df_fato.write_parquet(tmp_fato)
        tmp_fato.replace(out_fato)
        logger.info("Fato vento INMET salvo: %s (%d registros).", out_fato.name, df_fato.height)
        return out_dim, out_fato


if __name__ == "__main__":
    from src.core.config.logging_config import configurar_logging

    configurar_logging()
    FatoVentoInmetETL().execute()
