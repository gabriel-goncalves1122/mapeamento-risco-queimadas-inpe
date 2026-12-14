"""
Extrator do Cadastro Nacional de Estabelecimentos de Saúde (`CnesHospitaisExtractor`).

Combina o dump oficial de estabelecimentos CNES no OpenDataSUS (AWS S3) com os
catálogos REST de tipos de unidade (OpenDataSUS) e municípios (IBGE Localidades),
gravando `tbEstabelecimento202603.csv`, `tbTipoUnidade202603.csv` e
`tbMunicipio202603.csv` em `data/bronze/datasus/cnes_aux/` (FCIS).
"""
from __future__ import annotations

import datetime
import json
import logging
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import polars as pl
import requests

from src.core.config.constants import DATASUS_DIR
from src.core.contracts.contracts import ExecutablePipelineStep

logger = logging.getLogger(__name__)

URL_CNES_S3_ZIP = "https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/CNES/cnes_estabelecimentos_csv.zip"
URL_CNES_TIPO_UNIDADE = "https://apidadosabertos.saude.gov.br/cnes/tipounidades"
URL_IBGE_MUNICIPIOS = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"


def transformar_tipos_unidade_cnes(payload: dict[str, Any]) -> pd.DataFrame:
    """Função pura (Functional Core): converte JSON de `/cnes/tipounidades` em tabela CNES."""
    registros = [
        {
            "CO_TIPO_UNIDADE": str(item["codigo_tipo_unidade"]).zfill(2),
            "DS_TIPO_UNIDADE": str(item.get("descricao_tipo_unidade", "")).strip(),
        }
        for item in payload.get("tipos_unidade", [])
        if item.get("codigo_tipo_unidade") is not None
    ]
    return pd.DataFrame(registros, columns=["CO_TIPO_UNIDADE", "DS_TIPO_UNIDADE"])


def transformar_municipios_cnes(localidades: list[dict[str, Any]]) -> pd.DataFrame:
    """Função pura (Functional Core): converte IBGE Localidades para `tbMunicipio` (IBGE 6 dígitos)."""
    registros: list[dict[str, str]] = []
    for item in localidades:
        cod7 = str(item.get("id", "")).strip()
        if len(cod7) < 6:
            continue
        uf_sigla = (
            ((item.get("microrregiao") or {}).get("mesorregiao") or {}).get("UF") or {}
        ).get("sigla") or (
            ((item.get("regiao-imediata") or {}).get("regiao-intermediaria") or {}).get("UF") or {}
        ).get("sigla") or ""
        registros.append(
            {
                "CO_MUNICIPIO": cod7[:6],
                "NO_MUNICIPIO": str(item.get("nome", "")).strip(),
                "CO_SIGLA_ESTADO": str(uf_sigla).strip(),
            }
        )
    return pd.DataFrame(registros, columns=["CO_MUNICIPIO", "NO_MUNICIPIO", "CO_SIGLA_ESTADO"])


def normalizar_estabelecimentos_cnes_polars(csv_bruto: Path, csv_destino: Path) -> int:
    """
    Função pura de transformação colunar via Polars (`scan_csv` -> `sink_csv`/`write_csv`):
    alinha `CO_IBGE` -> `CO_MUNICIPIO_GESTOR` e deriva `TP_ESTAB_SEMPRE_ABERTO` a partir
    do turno de atendimento (`CO_TURNO_ATENDIMENTO == '06'` ou `'24'` na descrição).
    """
    lf = pl.scan_csv(csv_bruto, separator=";", infer_schema_length=0, encoding="utf8-lossy")
    nomes = set(lf.collect_schema().names())

    col_muni = "CO_MUNICIPIO_GESTOR" if "CO_MUNICIPIO_GESTOR" in nomes else "CO_IBGE"
    exprs: list[pl.Expr] = [
        pl.col("CO_CNES"),
        pl.col("NO_FANTASIA"),
        pl.col(col_muni).alias("CO_MUNICIPIO_GESTOR"),
        pl.col("TP_UNIDADE"),
        pl.col("NU_LATITUDE"),
        pl.col("NU_LONGITUDE"),
    ]

    if "TP_ESTAB_SEMPRE_ABERTO" in nomes:
        exprs.append(pl.col("TP_ESTAB_SEMPRE_ABERTO"))
    elif "DS_TURNO_ATENDIMENTO" in nomes and "CO_TURNO_ATENDIMENTO" in nomes:
        exprs.append(
            pl.when(
                (pl.col("CO_TURNO_ATENDIMENTO").str.strip_chars() == "06")
                | (pl.col("DS_TURNO_ATENDIMENTO").str.to_uppercase().str.contains("24"))
            )
            .then(pl.lit("S"))
            .otherwise(pl.lit("N"))
            .alias("TP_ESTAB_SEMPRE_ABERTO")
        )
    else:
        exprs.append(pl.lit("N").alias("TP_ESTAB_SEMPRE_ABERTO"))

    df_out = lf.select(exprs).collect()
    destino_tmp = csv_destino.with_suffix(".csv.tmp")
    df_out.write_csv(destino_tmp, separator=";")
    destino_tmp.replace(csv_destino)
    return df_out.height


class CnesHospitaisExtractor(ExecutablePipelineStep[dict[str, Path]]):
    """Extrator OO Shell das tabelas CNES/DATASUS para `data/bronze/datasus/cnes_aux/`."""

    def __init__(
        self,
        output_dir: str | Path | None = None,
        url_zip: str = URL_CNES_S3_ZIP,
        url_tipos: str = URL_CNES_TIPO_UNIDADE,
        url_municipios: str = URL_IBGE_MUNICIPIOS,
        timeout_s: float = 180.0,
        http_client: Any | None = None,
    ) -> None:
        self.output_dir = Path(output_dir) if output_dir else (Path(DATASUS_DIR) / "cnes_aux")
        self.url_zip = url_zip
        self.url_tipos = url_tipos
        self.url_municipios = url_municipios
        self.timeout_s = timeout_s
        self._http_client = http_client or requests

    def _registrar_proveniencia(self, registro: dict[str, Any]) -> None:
        prov_path = self.output_dir / "proveniencia.jsonl"
        with open(prov_path, "a", encoding="utf-8") as fp:
            fp.write(json.dumps(registro, ensure_ascii=False) + "\n")

    def _run(self, *args: Any, **kwargs: Any) -> dict[str, Path]:
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 1. Tipos de unidade CNES
        resp_tipos = self._http_client.get(self.url_tipos, timeout=self.timeout_s)
        if resp_tipos.status_code != 200:
            raise RuntimeError(f"Falha ao consultar tipos CNES ({resp_tipos.status_code}).")
        df_tipos = transformar_tipos_unidade_cnes(resp_tipos.json())
        tipos_path = self.output_dir / "tbTipoUnidade202603.csv"
        tipos_tmp = self.output_dir / "tbTipoUnidade202603.csv.tmp"
        df_tipos.to_csv(tipos_tmp, sep=";", index=False, encoding="latin-1")
        tipos_tmp.replace(tipos_path)

        # 2. Municípios (6 dígitos IBGE)
        resp_muni = self._http_client.get(self.url_municipios, timeout=self.timeout_s)
        if resp_muni.status_code != 200:
            raise RuntimeError(f"Falha ao consultar municípios IBGE ({resp_muni.status_code}).")
        df_muni = transformar_municipios_cnes(resp_muni.json())
        muni_path = self.output_dir / "tbMunicipio202603.csv"
        muni_tmp = self.output_dir / "tbMunicipio202603.csv.tmp"
        df_muni.to_csv(muni_tmp, sep=";", index=False, encoding="latin-1")
        muni_tmp.replace(muni_path)

        # 3. Estabelecimentos CNES (ZIP S3)
        zip_tmp = self.output_dir / "cnes_estabelecimentos_csv.zip.tmp"
        raw_csv_tmp = self.output_dir / "cnes_estabelecimentos_raw.csv.tmp"
        estab_path = self.output_dir / "tbEstabelecimento202603.csv"

        logger.info("Baixando base CNES OpenDataSUS: %s", self.url_zip)
        resp_zip = self._http_client.get(self.url_zip, stream=True, timeout=self.timeout_s)
        if resp_zip.status_code != 200:
            raise RuntimeError(f"Falha ao baixar ZIP CNES ({resp_zip.status_code}).")

        with open(zip_tmp, "wb") as fp:
            if hasattr(resp_zip, "iter_content"):
                for chunk in resp_zip.iter_content(chunk_size=65536):
                    if chunk:
                        fp.write(chunk)
            else:
                fp.write(resp_zip.content)

        total_estab = 0
        try:
            with zipfile.ZipFile(zip_tmp, "r") as zf:
                csv_interno = next(n for n in zf.namelist() if n.lower().endswith(".csv"))
                with zf.open(csv_interno) as src_fp, open(raw_csv_tmp, "wb") as dst_fp:
                    dst_fp.write(src_fp.read())
            total_estab = normalizar_estabelecimentos_cnes_polars(raw_csv_tmp, estab_path)
        finally:
            for tmp_file in (zip_tmp, raw_csv_tmp):
                if tmp_file.exists():
                    tmp_file.unlink()

        self._registrar_proveniencia(
            {
                "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "fonte": "DATASUS_OPENDATASUS_S3",
                "url_zip": self.url_zip,
                "arquivos": [estab_path.name, tipos_path.name, muni_path.name],
                "estabelecimentos": total_estab,
            }
        )
        logger.info("CNES salvo com %d estabelecimentos em %s.", total_estab, self.output_dir)
        return {"estabelecimentos": estab_path, "tipos": tipos_path, "municipios": muni_path}
