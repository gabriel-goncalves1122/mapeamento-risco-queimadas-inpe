"""
Pipeline ETL da Dimensão de Hospitais e Unidades de Saúde (`ETLDimHospitais`).

Integra as tabelas brutas do CNES/DATASUS, delega taxonomia e reparo de
coordenadas ao núcleo funcional (`hospitais_transformacoes.py`) e resolve FKs
espaciais contra Municípios (IBGE) e Terras Indígenas (FUNAI) no padrão FCIS.
"""
from __future__ import annotations

import os
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import polars as pl

from src.core.config.constants import (
    DATASUS_DIR,
    DIMENSIONS_DIR,
    EPSG_METRICO,
    FUNAI_DIR,
    IBGE_DIR,
    NOT_INFORMED,
)
from src.processamento.etl.hospitais_transformacoes import (
    classificar_atendimento,
    classificar_capacidade_saude,
    classificar_categoria_unidade,
    classificar_unidade_critica,
    limpar_coord,
    normalizar_coordenadas_dataframe,
)
from src.processamento.utils.auxiliares_texto import limpar_codigo
from src.processamento.utils.base import BaseETL
from src.processamento.utils.chaves import normalizar_codigo_ibge
from src.processamento.utils.dimensoes_espaciais import (
    carregar_municipios_geo,
    carregar_terras_indigenas_geo,
)
from src.processamento.utils.limpadores import limpar_serie_texto_druid

AUX_DIR = os.path.join(str(DATASUS_DIR), "cnes_aux")
ARQUIVO_PRINCIPAL = "tbEstabelecimento202603.csv"
ARQUIVO_MUNICIPIOS = "tbMunicipio202603.csv"
ARQUIVO_TIPO_UNIDADE = "tbTipoUnidade202603.csv"
OUTPUT_CSV = os.path.join(str(DIMENSIONS_DIR), "dim_hospitais_cnes.csv")

# Alias de compatibilidade para callers/testes existentes
_normalizar_coordenadas_dataframe = normalizar_coordenadas_dataframe


class ETLDimHospitais(BaseETL):
    """ETL da dimensão assistencial `dim_hospitais_cnes.csv` com enriquecimento geográfico."""

    def __init__(
        self,
        input_path: str | Path | None = None,
        output_path: str | Path | None = None,
        aux_dir: str | Path | None = None,
        ibge_dir: str | Path | None = None,
        funai_dir: str | Path | None = None,
    ) -> None:
        self.aux_dir = str(aux_dir or AUX_DIR)
        self.ibge_dir = str(ibge_dir or IBGE_DIR)
        self.funai_dir = str(funai_dir or FUNAI_DIR)
        super().__init__(
            input_path=input_path or os.path.join(self.aux_dir, ARQUIVO_PRINCIPAL),
            output_path=output_path or OUTPUT_CSV,
            expected_geom_type="Point",
        )

    def _adicionar_municipio_espacial(self, gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Determina o `codigo_ibge` real da unidade via interseção espacial, usando
        `sjoin_nearest` métrico (EPSG:5880) para unidades costeiras/fronteiriças fora da malha.
        """
        municipios = carregar_municipios_geo(self.ibge_dir)
        pontos = gdf.reset_index(names="_rowid")[["_rowid", "geometry"]]
        join = gpd.sjoin(pontos, municipios, how="left", predicate="intersects")
        join = join.drop_duplicates(subset=["_rowid"]).set_index("_rowid")

        codigo_espacial = join["codigo_ibge"].reindex(gdf.index).fillna(NOT_INFORMED)
        gdf["codigo_ibge_municipio"] = codigo_espacial.values
        gdf["match_status_municipio"] = "OK_ESPACIAL"

        sem_espacial = gdf["codigo_ibge_municipio"] == NOT_INFORMED
        if sem_espacial.any():
            pontos_m = (
                gdf.loc[sem_espacial]
                .reset_index(names="_rowid")[["_rowid", "geometry"]]
                .to_crs(epsg=EPSG_METRICO)
            )
            municipios_m = municipios.to_crs(epsg=EPSG_METRICO)
            nearest = (
                gpd.sjoin_nearest(
                    pontos_m,
                    municipios_m[["codigo_ibge", "geometry"]],
                    how="left",
                )
                .drop_duplicates(subset=["_rowid"])
                .set_index("_rowid")
            )
            gdf.loc[nearest.index, "codigo_ibge_municipio"] = nearest["codigo_ibge"].fillna(NOT_INFORMED)
            gdf.loc[nearest.index, "match_status_municipio"] = "FALLBACK_MUNICIPIO_PROXIMO"

        gdf.loc[gdf["codigo_ibge_municipio"] == NOT_INFORMED, "match_status_municipio"] = "SEM_MUNICIPIO"
        gdf["codigo_ibge"] = gdf["codigo_ibge_municipio"]
        return gdf

    def _adicionar_terra_indigena_proxima(self, gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """Calcula a distância em km até a Terra Indígena mais próxima em projeção métrica."""
        terras = carregar_terras_indigenas_geo(self.funai_dir)
        gdf["codigo_ti_proxima"] = NOT_INFORMED
        gdf["distancia_ti_km"] = None
        gdf["dentro_terra_indigena"] = 0

        if terras.empty or gdf.empty:
            return gdf

        pontos_m = gdf.reset_index(names="_rowid")[["_rowid", "geometry"]].to_crs(epsg=EPSG_METRICO)
        terras_m = terras.to_crs(epsg=EPSG_METRICO)
        nearest = (
            gpd.sjoin_nearest(
                pontos_m,
                terras_m[["codigo_ti", "geometry"]],
                how="left",
                distance_col="distancia_m",
            )
            .drop_duplicates(subset=["_rowid"])
            .set_index("_rowid")
        )

        gdf["codigo_ti_proxima"] = nearest["codigo_ti"].reindex(gdf.index).fillna(NOT_INFORMED).values
        distancia_m = nearest["distancia_m"].reindex(gdf.index)
        gdf["distancia_ti_km"] = (distancia_m / 1000.0).round(3).values
        gdf["dentro_terra_indigena"] = distancia_m.fillna(-1).eq(0).astype(int).values
        return gdf

    def extract(self) -> gpd.GeoDataFrame:
        """Lê os 3 CSVs relacionais do CNES via Polars e reconstrói os pontos geográficos."""
        colunas_estab = [
            "CO_CNES", "NO_FANTASIA", "CO_MUNICIPIO_GESTOR",
            "TP_UNIDADE", "TP_ESTAB_SEMPRE_ABERTO", "NU_LATITUDE", "NU_LONGITUDE",
        ]
        try:
            lf_estab = pl.scan_csv(
                self.input_path, separator=";", infer_schema_length=0, encoding="utf8-lossy"
            )
            cols_presentes = [c for c in colunas_estab if c in lf_estab.collect_schema().names()]
            df = lf_estab.select(cols_presentes).collect().to_pandas()
            df_muni = pl.read_csv(
                os.path.join(self.aux_dir, ARQUIVO_MUNICIPIOS),
                separator=";", infer_schema_length=0, encoding="utf8-lossy",
                columns=["CO_MUNICIPIO", "NO_MUNICIPIO", "CO_SIGLA_ESTADO"],
            ).to_pandas()
            df_tipo = pl.read_csv(
                os.path.join(self.aux_dir, ARQUIVO_TIPO_UNIDADE),
                separator=";", infer_schema_length=0, encoding="utf8-lossy",
                columns=["CO_TIPO_UNIDADE", "DS_TIPO_UNIDADE"],
            ).to_pandas()
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"Erro ao ler arquivos do CNES: {exc}") from exc

        df["CO_CNES"] = df["CO_CNES"].fillna("NAO INFORMADO").astype(str).str.strip()
        for col in ("CO_MUNICIPIO_GESTOR", "TP_UNIDADE"):
            unicos = df[col].unique()
            mapa = {v: limpar_codigo(v) for v in unicos}
            df[col] = df[col].map(mapa)

        df = normalizar_coordenadas_dataframe(df)

        df_muni["CO_MUNICIPIO"] = df_muni["CO_MUNICIPIO"].apply(limpar_codigo)
        df_tipo["CO_TIPO_UNIDADE"] = df_tipo["CO_TIPO_UNIDADE"].apply(limpar_codigo)

        df = pd.merge(
            df,
            df_muni[["CO_MUNICIPIO", "NO_MUNICIPIO", "CO_SIGLA_ESTADO"]],
            left_on="CO_MUNICIPIO_GESTOR",
            right_on="CO_MUNICIPIO",
            how="left",
        )
        df = pd.merge(
            df,
            df_tipo[["CO_TIPO_UNIDADE", "DS_TIPO_UNIDADE"]],
            left_on="TP_UNIDADE",
            right_on="CO_TIPO_UNIDADE",
            how="left",
        )

        return gpd.GeoDataFrame(
            df,
            geometry=gpd.points_from_xy(df.longitude, df.latitude),
            crs="EPSG:4326",
        )

    def transform(self, gdf: gpd.GeoDataFrame) -> pd.DataFrame:
        """Aplica taxonomia assistencial, relacionamentos espaciais e contrato `path_json`."""
        gdf["nome_hospital"] = limpar_serie_texto_druid(gdf["NO_FANTASIA"], fill_value="NAO INFORMADO")
        gdf["tipo_unidade"] = limpar_serie_texto_druid(gdf["DS_TIPO_UNIDADE"], fill_value="TIPO NAO INFORMADO")
        gdf["municipios_nome"] = limpar_serie_texto_druid(gdf["NO_MUNICIPIO"], fill_value="DESCONHECIDO")
        gdf["estado_sigla"] = limpar_serie_texto_druid(gdf["CO_SIGLA_ESTADO"], fill_value="NI")

        aberto_24h = gdf["TP_ESTAB_SEMPRE_ABERTO"].fillna("N").astype(str).str.strip().str.upper() == "S"
        gdf["funciona_24h"] = np.where(aberto_24h, "SIM", "NAO")

        # Mapeia combinações únicas em O(U) em vez de .apply(axis=1)
        pares_tipo = pd.MultiIndex.from_arrays([gdf["TP_UNIDADE"], gdf["DS_TIPO_UNIDADE"].fillna("")])
        mapa_cat = {par: classificar_categoria_unidade(par[0], par[1]) for par in pares_tipo.unique()}
        gdf["categoria_unidade"] = pares_tipo.map(mapa_cat).to_numpy()

        pares_cap = pd.MultiIndex.from_arrays([gdf["categoria_unidade"], gdf["funciona_24h"]])
        unicos_cap = pares_cap.unique()
        gdf["classe_capacidade_saude"] = pares_cap.map(
            {p: classificar_capacidade_saude(p[0], p[1]) for p in unicos_cap}
        ).to_numpy()
        gdf["tipo_unidade_critica"] = pares_cap.map(
            {p: classificar_unidade_critica(p[0], p[1]) for p in unicos_cap}
        ).to_numpy()
        gdf["categoria_atendimento"] = pares_cap.map(
            {p: classificar_atendimento(p[0], p[1]) for p in unicos_cap}
        ).to_numpy()

        lon_str = gdf.geometry.x.round(6).astype(str)
        lat_str = gdf.geometry.y.round(6).astype(str)
        gdf["path_json"] = "[[" + lon_str + ", " + lat_str + "]]"
        mapa_ibge = {v: normalizar_codigo_ibge(v) for v in gdf["CO_MUNICIPIO_GESTOR"].unique()}
        gdf["codigo_ibge_cnes"] = gdf["CO_MUNICIPIO_GESTOR"].map(mapa_ibge)
        gdf["codigo_cnes"] = gdf["CO_CNES"].astype(str).str.replace(r"\D", "", regex=True).replace("", "NAO INFORMADO")

        gdf = self._adicionar_municipio_espacial(gdf)
        gdf = self._adicionar_terra_indigena_proxima(gdf)

        ordem_final = [
            "codigo_cnes", "nome_hospital", "tipo_unidade", "categoria_unidade",
            "tipo_unidade_critica", "categoria_atendimento", "classe_capacidade_saude",
            "funciona_24h", "codigo_ibge",
            "codigo_ti_proxima", "distancia_ti_km", "dentro_terra_indigena",
            "latitude", "longitude", "path_json",
        ]

        df_final = pd.DataFrame(gdf[ordem_final]).copy()
        return df_final.drop_duplicates(subset=["codigo_cnes"])


def executar() -> pd.DataFrame | None:
    """Ponto de entrada CLI e de orquestração."""
    return ETLDimHospitais().execute()


__all__ = [
    "ETLDimHospitais",
    "classificar_atendimento",
    "classificar_capacidade_saude",
    "classificar_categoria_unidade",
    "classificar_unidade_critica",
    "executar",
    "limpar_coord",
]


if __name__ == "__main__":
    executar()
