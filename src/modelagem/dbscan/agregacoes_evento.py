"""
Núcleo Funcional (Functional Core) para pré-processamento, clusterização ST-DBSCAN
e agregação estatística de eventos de incêndio.

Todas as funções aqui são puras, determinísticas e sem dependência de estado ou I/O,
permitindo execução vetorizada e testes unitários instantâneos.
"""
from __future__ import annotations

import hashlib
import math
from collections import Counter
from typing import Any, Iterable

import geopandas as gpd
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

from src.core.config.constants import (
    BRAZIL_LAT_MAX,
    BRAZIL_LAT_MIN,
    BRAZIL_LON_MAX,
    BRAZIL_LON_MIN,
    NOT_INFORMED,
)
from src.processamento.utils.limpadores import (
    limpar_serie_numerica_nullable,
    limpar_serie_texto_druid,
)


def preparar_dataframe_focos(
    df_bruto: pd.DataFrame,
    colunas_brutas: Iterable[str],
    max_duration_days: float,
) -> pd.DataFrame:
    """
    Higieniza coordenadas, timestamps e métricas climáticas de forma vetorizada,
    descartando pontos sem FRP positivo ou fora do território brasileiro.
    """
    df = df_bruto.copy()
    for coluna in colunas_brutas:
        if coluna not in df.columns:
            df[coluna] = None

    df["datahora_dt"] = pd.to_datetime(df["DataHora"], errors="coerce")
    df["latitude"] = limpar_serie_numerica_nullable(df["Latitude"])
    df["longitude"] = limpar_serie_numerica_nullable(df["Longitude"])
    df["frp"] = limpar_serie_numerica_nullable(df["FRP"]).fillna(0.0)
    df["risco_fogo"] = limpar_serie_numerica_nullable(df["RiscoFogo"]).fillna(0.0)
    df["dias_sem_chuva"] = limpar_serie_numerica_nullable(df["DiaSemChuva"]).fillna(0.0)
    df["precipitacao_mm"] = limpar_serie_numerica_nullable(df["Precipitacao"]).fillna(0.0)

    mascara = (
        df["datahora_dt"].notna()
        & (df["frp"] > 0.0)
        & df["latitude"].between(BRAZIL_LAT_MIN, BRAZIL_LAT_MAX)
        & df["longitude"].between(BRAZIL_LON_MIN, BRAZIL_LON_MAX)
        & ~((df["latitude"] == 0.0) & (df["longitude"] == 0.0))
    )
    df = df.loc[mascara].copy()
    if df.empty:
        return df

    df["pais_origem"] = limpar_serie_texto_druid(df["Pais"])
    df["fk_bioma"] = limpar_serie_texto_druid(df["Bioma"])
    df["fk_satelite_sensor"] = limpar_serie_texto_druid(df["Satelite"])

    risco_arr = np.maximum(df["risco_fogo"].to_numpy(dtype=float), 0.0)
    dias_arr = np.maximum(df["dias_sem_chuva"].to_numpy(dtype=float), 0.0)
    chuva_arr = np.maximum(df["precipitacao_mm"].to_numpy(dtype=float), 0.0)
    frp_arr = np.maximum(df["frp"].to_numpy(dtype=float), 0.0)

    df["indice_condicao_ambiental"] = np.round(
        risco_arr * np.log1p(dias_arr) / (1.0 + chuva_arr), 6
    )
    df["indice_queimada_evento"] = np.round(
        np.log1p(frp_arr) * (1.0 + risco_arr) * (1.0 + np.log1p(dias_arr)) / (1.0 + chuva_arr),
        6,
    )

    segundos_janela = max(max_duration_days, 1.0) * 24 * 3600
    epoch = pd.Timestamp("1970-01-01")
    df["janela_evento"] = (
        (df["datahora_dt"] - epoch).dt.total_seconds() // segundos_janela
    ).astype("int64")
    return df.sort_values("datahora_dt")


def clusterizar_janela_dbscan(
    grupo_janela: pd.DataFrame,
    pontos_metricos: gpd.GeoSeries,
    eps_km: float,
    eps_dias: float,
    min_samples: int,
) -> pd.DataFrame:
    """
    Aplica ST-DBSCAN 3D (x_km, y_km, tempo_escalado_km) sobre uma janela temporal
    e retorna o DataFrame anotado com a coluna `cluster_evento`.
    """
    trabalho = grupo_janela.copy()
    trabalho["x_km"] = pontos_metricos.x / 1000.0
    trabalho["y_km"] = pontos_metricos.y / 1000.0

    min_time = trabalho["datahora_dt"].min()
    tempo_dias = (trabalho["datahora_dt"] - min_time).dt.total_seconds() / (24 * 3600)
    # Escala a dimensão temporal para a mesma métrica espacial de eps_km no DBSCAN 3D
    trabalho["tempo_escalado_km"] = tempo_dias * (eps_km / max(eps_dias, 0.001))

    matriz = trabalho[["x_km", "y_km", "tempo_escalado_km"]].to_numpy()
    trabalho["cluster_evento"] = DBSCAN(
        eps=eps_km,
        min_samples=min_samples,
        algorithm="kd_tree",
        n_jobs=-1,
    ).fit_predict(matriz)
    return trabalho


def _media_segura(serie: pd.Series) -> float:
    valor = pd.to_numeric(serie, errors="coerce").dropna().mean()
    if pd.isna(valor) or math.isinf(float(valor)):
        return 0.0
    return round(float(valor), 6)


def _soma_segura(serie: pd.Series) -> float:
    return round(float(pd.to_numeric(serie, errors="coerce").fillna(0.0).sum()), 6)


def _max_seguro(serie: pd.Series) -> float:
    valores = pd.to_numeric(serie, errors="coerce").dropna()
    return round(float(valores.max()), 6) if not valores.empty else 0.0


def _modo_texto(serie: pd.Series) -> str:
    valores = [str(v) for v in serie.dropna() if str(v).strip()]
    return Counter(valores).most_common(1)[0][0] if valores else NOT_INFORMED


def agregar_metricas_evento(grupo: pd.DataFrame) -> dict[str, Any]:
    """Consolida métricas temporais, climáticas e modos categóricos de um cluster."""
    data_inicio = grupo["datahora_dt"].min()
    data_fim = grupo["datahora_dt"].max()
    duracao_horas = max((data_fim - data_inicio).total_seconds() / 3600.0, 0.0)

    return {
        "data_inicio_dt": data_inicio,
        "data_fim_dt": data_fim,
        "data_inicio": data_inicio.strftime("%Y-%m-%d %H:%M:%S"),
        "data_fim": data_fim.strftime("%Y-%m-%d %H:%M:%S"),
        "duracao_horas": round(duracao_horas, 6),
        "duracao_dias": round(duracao_horas / 24.0, 6),
        "pais_origem": _modo_texto(grupo["pais_origem"]),
        "fk_bioma": _modo_texto(grupo["fk_bioma"]),
        "fk_satelite_sensor": _modo_texto(grupo["fk_satelite_sensor"]),
        "total_focos": int(len(grupo)),
        "soma_frp": _soma_segura(grupo["frp"]),
        "media_frp": _media_segura(grupo["frp"]),
        "max_frp": _max_seguro(grupo["frp"]),
        "media_risco_fogo": _media_segura(grupo["risco_fogo"]),
        "max_risco_fogo": _max_seguro(grupo["risco_fogo"]),
        "media_dias_sem_chuva": _media_segura(grupo["dias_sem_chuva"]),
        "media_precipitacao_mm": _media_segura(grupo["precipitacao_mm"]),
        "indice_condicao_ambiental_medio": _media_segura(grupo["indice_condicao_ambiental"]),
        "indice_queimada_evento_medio": _media_segura(grupo["indice_queimada_evento"]),
        "indice_queimada_evento_max": _max_seguro(grupo["indice_queimada_evento"]),
    }


def gerar_fire_event_id(
    data_inicio: pd.Timestamp,
    data_fim: pd.Timestamp,
    cluster_id: int,
    lat: float,
    lon: float,
    total_focos: int,
) -> str:
    """Gera identificador determinístico único para o evento clusterizado."""
    inicio = data_inicio.strftime("%Y%m%d%H%M%S")
    fim = data_fim.strftime("%Y%m%d%H%M%S")
    base = f"{inicio}|{fim}|{cluster_id}|{round(lat, 5)}|{round(lon, 5)}|{total_focos}"
    digest = hashlib.sha1(base.encode("utf-8")).hexdigest()[:10]
    return f"EVT_{inicio}_{digest}"


def lista_ou_nao_informado(valores: Iterable[str], fallback: str) -> list[str]:
    limpos = sorted({str(valor) for valor in valores if valor and valor != NOT_INFORMED})
    if limpos:
        return limpos
    if fallback and fallback != NOT_INFORMED:
        return [str(fallback)]
    return [NOT_INFORMED]


def qtd_codigos_validos(valores: Iterable[str]) -> int:
    return sum(1 for valor in valores if valor and valor != NOT_INFORMED)


def mais_frequente(valores: Iterable[str], fallback: str) -> str:
    limpos = [str(valor) for valor in valores if valor and valor != NOT_INFORMED]
    return Counter(limpos).most_common(1)[0][0] if limpos else (fallback or NOT_INFORMED)
