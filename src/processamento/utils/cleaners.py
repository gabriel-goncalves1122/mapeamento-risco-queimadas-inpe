"""
Módulo de funções puras de higienização textual e numérica para Apache Druid e Kafka.

Implementa o padrão Functional Core: funções sem estado para remoção de sentinelas
do INPE (-999), acentuação gráfica e caracteres incompatíveis com payloads analíticos,
incluindo variantes vetorizadas para alto throughput em DataFrames.
"""
from __future__ import annotations

import math
import re
import unicodedata
from typing import Any

import numpy as np
import pandas as pd

from src.core.config.constants import NOT_INFORMED


def limpar_numero(valor: Any, default: float = 0.0) -> float:
    """
    Converte strings numéricas com vírgula decimal ou sufixo de unidade (ex: '138.00 kV')
    em float finito, retornando `default` diante de nulos, NaN ou Infinito.
    """
    try:
        if valor is None or pd.isna(valor):
            return default

        texto = str(valor).strip().replace(",", ".")
        texto = re.sub(r"[^0-9.\-]", "", texto)
        if not texto:
            return default

        numero = float(texto)
        if math.isnan(numero) or math.isinf(numero):
            return default
        return numero
    except Exception:
        return default


def limpar_valor_numerico_nullable(valor: Any) -> float | None:
    """
    Variante nullable para telemetria satelital: retorna `None` em vez de `0.0`
    quando a leitura do sensor INPE está ausente ou marcada como inválida (<= -900).
    """
    try:
        if valor is None or pd.isna(valor):
            return None
        texto = str(valor).strip().replace(",", ".")
        if not texto:
            return None
        f_valor = float(texto)
        if math.isnan(f_valor) or math.isinf(f_valor) or f_valor <= -900:
            return None
        return f_valor
    except (ValueError, TypeError):
        return None


def limpar_valor_numerico(valor: Any) -> float:
    """
    Converte outliers do INPE (<= -900, NaN, Inf) em 0.0 para evitar
    rejeição de JSON pelo serializer estrito do Kafka/Druid.
    """
    limpo = limpar_valor_numerico_nullable(valor)
    return limpo if limpo is not None else 0.0


def limpar_serie_numerica_nullable(serie: pd.Series) -> pd.Series:
    """
    Versão vetorizada de `limpar_valor_numerico_nullable` para DataFrames.
    Converte strings com vírgula decimal, trata NaN/Inf e mascara sentinelas INPE (<= -900) como NaN.
    """
    if serie.empty:
        return pd.Series([], index=serie.index, dtype="float64")

    if pd.api.types.is_numeric_dtype(serie):
        numerica = serie.astype("float64")
    else:
        limpa = serie.astype("string").str.strip().str.replace(",", ".", regex=False)
        numerica = pd.to_numeric(limpa, errors="coerce").astype("float64")

    valida = np.isfinite(numerica.to_numpy(dtype="float64", na_value=np.nan)) & (numerica > -900)
    return numerica.where(valida, np.nan)


def limpar_texto_druid(texto: Any) -> str:
    """
    Padroniza strings descritivas para lookups e dimensões no Druid:
    caixa alta, sem acentos (NFD) e livre de aspas/quebras de linha.
    """
    if pd.isna(texto) or not str(texto).strip():
        return NOT_INFORMED

    t = str(texto).replace('"', "").replace("\n", " ").replace("\r", " ").strip().upper()
    t_clean = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    return t_clean if t_clean else NOT_INFORMED


def limpar_serie_texto_druid(serie: pd.Series, fill_value: str | None = None) -> pd.Series:
    """
    Normaliza uma Series usando mapeamento em O(U) sobre valores únicos.
    Evita executar normalização Unicode linha a linha em colunas repetitivas.
    """
    if serie.empty:
        return serie.astype("object")

    s = serie if fill_value is None else serie.fillna(fill_value)
    unicos = pd.unique(s)
    mapa = {val: limpar_texto_druid(val) for val in unicos}
    return s.map(mapa)


def gerar_chave_join(texto: Any) -> str:
    """
    Normaliza nomes para cruzamento tabular (`pd.merge`), descartando sufixos
    entre parênteses (ex: códigos MapBiomas) e pontuação.
    """
    if pd.isna(texto):
        return ""

    t = str(texto).split("(")[0].strip().upper()
    t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^A-Z0-9 ]", "", t)
    return t.strip()


def limpar_wkt(wkt_string: Any) -> str:
    """Remove quebras de linha em strings WKT que quebram linhas de CSV."""
    if pd.isna(wkt_string):
        return ""
    return str(wkt_string).replace("\n", "").replace("\r", "").strip()
