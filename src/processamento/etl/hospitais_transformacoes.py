"""
Núcleo Funcional (Functional Core) da dimensão assistencial CNES (`dim_hospitais`).

Contém exclusivamente funções puras e sem estado para conversão/reparo de
coordenadas e classificação tática de capacidade hospitalar.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.core.config.constants import (
    BRAZIL_LAT_MAX,
    BRAZIL_LAT_MIN,
    BRAZIL_LON_MAX,
    BRAZIL_LON_MIN,
)
from src.processamento.utils.auxiliares_geo import normalizar_par_coordenadas
from src.processamento.utils.auxiliares_texto import limpar_codigo
from src.processamento.utils.limpadores import limpar_texto_druid


def limpar_coord(valor: object) -> float | None:
    """Converte strings com vírgula ou números para float, tratando nulos com segurança."""
    if pd.isna(valor):
        return None
    try:
        return float(str(valor).strip().replace(",", "."))
    except ValueError:
        return None


def classificar_categoria_unidade(codigo_tipo: object, tipo_unidade: object) -> str:
    """Agrupa códigos TP_UNIDADE do CNES em categorias táticas de resposta a emergências."""
    codigo = limpar_codigo(codigo_tipo)
    tipo = limpar_texto_druid(tipo_unidade)
    hospitais = {"05", "07", "15", "20", "21", "61", "62", "73"}
    atencao_basica = {"01", "02", "71", "72"}
    apoio_diagnostico = {"39", "67", "80"}
    regulacao_gestao = {"64", "68", "76", "81", "82", "84"}
    unidade_movel = {"32", "40", "42"}
    vigilancia = {"50", "85", "83"}
    consultorios = {"04", "22", "36", "77", "78", "79"}
    farmacia = {"43"}

    if codigo in hospitais or "HOSPITAL" in tipo or "PRONTO" in tipo:
        return "HOSPITAL_URGENCIA_EMERGENCIA"
    if codigo in atencao_basica:
        return "ATENCAO_BASICA"
    if codigo in apoio_diagnostico:
        return "APOIO_DIAGNOSTICO_LABORATORIAL"
    if codigo in regulacao_gestao:
        return "REGULACAO_GESTAO"
    if codigo in unidade_movel:
        return "UNIDADE_MOVEL"
    if codigo in vigilancia:
        return "VIGILANCIA_IMUNIZACAO"
    if codigo in consultorios:
        return "CONSULTORIO_ESPECIALIDADE"
    if codigo in farmacia:
        return "FARMACIA"
    if "SAUDE INDIGENA" in tipo:
        return "SAUDE_INDIGENA"
    return "OUTROS"


def _is_24h(funciona_24h: str) -> bool:
    return str(funciona_24h).strip().upper() in {"S", "SIM"}


def classificar_unidade_critica(categoria: str, funciona_24h: str) -> str:
    """Determina se o estabelecimento possui operação ininterrupta ou perfil crítico."""
    if categoria in {"HOSPITAL_URGENCIA_EMERGENCIA", "UNIDADE_MOVEL", "SAUDE_INDIGENA"} or _is_24h(funciona_24h):
        return "SIM"
    return "NAO"


def classificar_capacidade_saude(categoria: str, funciona_24h: str) -> str:
    """Classifica o escalonamento da capacidade médica e de internação."""
    if categoria == "HOSPITAL_URGENCIA_EMERGENCIA" and _is_24h(funciona_24h):
        return "ALTA_CAPACIDADE"
    if categoria == "HOSPITAL_URGENCIA_EMERGENCIA":
        return "MEDIA_CAPACIDADE"
    if categoria == "UNIDADE_MOVEL":
        return "RESPOSTA_MOVEL"
    if categoria == "SAUDE_INDIGENA":
        return "SAUDE_INDIGENA"
    if categoria == "ATENCAO_BASICA":
        return "ATENCAO_LOCAL"
    return "SUPORTE"


def classificar_atendimento(categoria: str, funciona_24h: str) -> str:
    """Padroniza a tipologia de atendimento para o dashboard analítico Superset."""
    if _is_24h(funciona_24h) and categoria == "HOSPITAL_URGENCIA_EMERGENCIA":
        return "CRITICO_24H"
    if categoria == "HOSPITAL_URGENCIA_EMERGENCIA":
        return "CRITICO"
    if categoria == "UNIDADE_MOVEL":
        return "MOBILIDADE_ASSISTENCIAL"
    if categoria == "SAUDE_INDIGENA":
        return "SAUDE_INDIGENA"
    if categoria == "ATENCAO_BASICA":
        return "ATENCAO_LOCAL"
    return "SUPORTE"


def normalizar_coordenadas_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Converte e valida coordenadas em lote: aplica fast-path vetorizado para pontos
    já válidos no Brasil e executa `normalizar_par_coordenadas` apenas nas exceções.
    """
    lat = pd.to_numeric(
        df["NU_LATITUDE"].astype("string").str.strip().str.replace(",", ".", regex=False),
        errors="coerce",
    )
    lon = pd.to_numeric(
        df["NU_LONGITUDE"].astype("string").str.strip().str.replace(",", ".", regex=False),
        errors="coerce",
    )
    df["latitude"] = lat
    df["longitude"] = lon

    fast_ok = (
        lat.between(BRAZIL_LAT_MIN, BRAZIL_LAT_MAX)
        & lon.between(BRAZIL_LON_MIN, BRAZIL_LON_MAX)
        & ~((lat == 0.0) & (lon == 0.0))
    )
    precisa_reparo = ~fast_ok & lat.notna() & lon.notna()
    if precisa_reparo.any():
        reparadas = df.loc[precisa_reparo].apply(
            lambda r: normalizar_par_coordenadas(r["latitude"], r["longitude"]),
            axis=1,
        )
        df.loc[precisa_reparo, ["latitude", "longitude"]] = reparadas

    df.loc[~fast_ok & ~precisa_reparo, ["latitude", "longitude"]] = np.nan
    return df[df["latitude"].notna() & df["longitude"].notna()].copy()
