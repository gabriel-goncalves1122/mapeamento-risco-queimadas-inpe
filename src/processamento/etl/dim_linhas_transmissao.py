"""
Pipeline ETL da Dimensão de Linhas de Transmissão ONS (`ETLDimLinhasTransmissao`).

Extrai tensão (kV) e extensão (km) dos metadados HTML do SIGEL/ANEEL, simplifica
geometrias lineares para renderização fluida no Superset e classifica criticidade elétrica.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import geopandas as gpd
import pandas as pd

from src.core.config.constants import ANEEL_DIR, DIMENSIONS_DIR
from src.processamento.utils.base import BaseETL
from src.processamento.utils.auxiliares_df import limpar_numero
from src.processamento.utils.auxiliares_geo import (
    adicionar_centroides,
    geometry_para_path_json,
    limpar_linestring_geometry,
)
from src.processamento.utils.auxiliares_texto import (
    extrair_popup_valor,
    extrair_uf_nome_linha,
    limpar_codigo,
)


class ETLDimLinhasTransmissao(BaseETL):
    """ETL da dimensão elétrica linear `dim_ons_linhas_transmissao.csv`."""

    def __init__(
        self,
        input_path: str | Path | None = None,
        output_path: str | Path | None = None,
    ) -> None:
        super().__init__(
            input_path=input_path or os.path.join(str(ANEEL_DIR), "linhas_transmissao_ons.geojson"),
            output_path=output_path or os.path.join(str(DIMENSIONS_DIR), "dim_ons_linhas_transmissao.csv"),
        )

    @staticmethod
    def _extrair_numero_texto(texto: object) -> float:
        if texto is None or pd.isna(texto):
            return 0.0
        t = str(texto).upper().replace(",", ".")
        # O ANEEL/ONS grafa decimais de kV como "13P8" em vez de "13.8" em diversos registros
        t = re.sub(r"(\d+)P(\d+)", r"\1.\2", t)
        match = re.search(r"(\d+(?:\.\d+)?)", t)
        return limpar_numero(match.group(1)) if match else 0.0

    def _extrair_tensao_popup_ou_nome(self, row: pd.Series) -> float:
        tensao = self._extrair_numero_texto(extrair_popup_valor(row.get("PopupInfo", ""), "Tensão"))
        if tensao > 0:
            return tensao
        nome_texto = str(row.get("Name", "")).upper().replace(",", ".")
        nome_texto = re.sub(r"(\d+)P(\d+)", r"\1.\2", nome_texto)
        match = re.search(r"LT\s+(\d+(?:\.\d+)?)\s*KV", nome_texto) or re.search(
            r"(\d+(?:\.\d+)?)\s*KV", nome_texto
        )
        return limpar_numero(match.group(1)) if match else 0.0

    def _extrair_extensao_popup(self, row: pd.Series) -> float:
        return self._extrair_numero_texto(extrair_popup_valor(row.get("PopupInfo", ""), "Extensão"))

    @staticmethod
    def _classificar_tensao(tensao_kv: float) -> str:
        if tensao_kv >= 500:
            return "EXTRA_ALTA"
        if tensao_kv >= 230:
            return "ALTA"
        if tensao_kv >= 69:
            return "MEDIA"
        return "BAIXA" if tensao_kv > 0 else "NAO_INFORMADO"

    @staticmethod
    def _classificar_extensao(extensao_km: float) -> str:
        if extensao_km >= 200:
            return "MUITO_LONGA"
        if extensao_km >= 50:
            return "LONGA"
        if extensao_km >= 10:
            return "MEDIA"
        return "CURTA" if extensao_km > 0 else "NAO_INFORMADA"

    @staticmethod
    def _classificar_criticidade_linha(tensao_kv: float, extensao_km: float) -> str:
        if tensao_kv >= 500:
            return "CRITICA"
        if tensao_kv >= 230 and extensao_km >= 50:
            return "ALTA"
        if tensao_kv >= 230:
            return "MEDIA_ALTA"
        if tensao_kv >= 69:
            return "MEDIA"
        return "BAIXA" if tensao_kv > 0 else "NAO_INFORMADA"

    @staticmethod
    def _extrair_nome_linha(valor: object) -> str:
        nome = limpar_codigo(valor)
        return " ".join(nome.split()) if nome != "NAO INFORMADO" else nome

    def _montar_nome_linha_visual(self, row: pd.Series) -> str:
        """Substitui códigos internos opacos do SIGEL por rótulos legíveis no Superset."""
        nome = self._extrair_nome_linha(row.get("Name", "NAO INFORMADO"))
        t = str(nome).strip().upper()
        is_technical = t in {"", "NAO INFORMADO"} or bool(re.fullmatch(r"[A-Z]{3,8}-?[A-Z0-9]{4,12}", t))

        if not is_technical:
            return nome
        tensao = row.get("tensao_kv", 0.0)
        oid = row.get("id_linha_transmissao", "SEM_ID")
        if tensao and tensao > 0:
            tensao_fmt = int(tensao) if float(tensao).is_integer() else tensao
            return f"LINHA LT {tensao_fmt} KV SEM_NOME OID {oid}"
        return f"LINHA TRANSMISSAO SEM_NOME OID {oid}"

    @staticmethod
    def _obter_id_linha(gdf: gpd.GeoDataFrame) -> pd.Series:
        if "OID" in gdf.columns:
            return gdf["OID"].astype(str)
        if "id" in gdf.columns:
            return gdf["id"].astype(str)
        return pd.Series(range(1, len(gdf) + 1), index=gdf.index).astype(str)

    def transform(self, gdf: gpd.GeoDataFrame) -> pd.DataFrame:
        """Transforma feições lineares da ANEEL em tabela dimensional com `path_json`."""
        if "Name" not in gdf.columns:
            gdf["Name"] = "NAO INFORMADO"
        if "PopupInfo" not in gdf.columns:
            gdf["PopupInfo"] = ""

        gdf["id_linha_transmissao"] = self._obter_id_linha(gdf)
        gdf["nome_linha_original"] = gdf["Name"].apply(self._extrair_nome_linha)
        popups = gdf["PopupInfo"].tolist()
        nomes_orig = gdf["nome_linha_original"].tolist()
        gdf["tensao_kv"] = [
            self._extrair_tensao_popup_ou_nome({"PopupInfo": p, "nome_linha_original": n})
            for p, n in zip(popups, nomes_orig)
        ]
        gdf["extensao_km"] = [
            self._extrair_extensao_popup({"PopupInfo": p})
            for p in popups
        ]
        gdf["nome_linha"] = [
            self._montar_nome_linha_visual({"nome_linha_original": n, "tensao_kv": t})
            for n, t in zip(nomes_orig, gdf["tensao_kv"])
        ]
        gdf["Shape_Length"] = (
            gdf["Shape_Length"].apply(limpar_numero) if "Shape_Length" in gdf.columns else 0.0
        )

        gdf["estado_sigla_estimado"] = gdf["nome_linha"].apply(extrair_uf_nome_linha)
        gdf["classe_tensao"] = gdf["tensao_kv"].apply(self._classificar_tensao)
        gdf["classe_extensao"] = gdf["extensao_km"].apply(self._classificar_extensao)
        gdf["classe_criticidade_linha"] = gdf.apply(
            lambda r: self._classificar_criticidade_linha(r["tensao_kv"], r["extensao_km"]), axis=1
        )

        gdf["geometry"] = gdf.geometry.apply(limpar_linestring_geometry)
        gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].copy()
        if gdf.empty:
            return pd.DataFrame()

        gdf["path_json"] = gdf.geometry.apply(geometry_para_path_json)
        gdf = adicionar_centroides(gdf)

        colunas_finais = [
            "id_linha_transmissao", "nome_linha", "tensao_kv",
            "classe_tensao", "extensao_km", "classe_extensao",
            "estado_sigla_estimado", "classe_criticidade_linha",
            "latitude", "longitude", "path_json",
        ]

        return pd.DataFrame(gdf[colunas_finais]).drop_duplicates(subset=["id_linha_transmissao"])


def executar() -> pd.DataFrame | None:
    """Ponto de entrada CLI e de orquestração."""
    return ETLDimLinhasTransmissao().execute()


processar_linhas_ons = executar


if __name__ == "__main__":
    executar()
