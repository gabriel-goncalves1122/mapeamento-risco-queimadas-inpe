"""
Funções puras de transformação e classificação da Dimensão de Terras Indígenas (Functional Core).
"""
from __future__ import annotations

from src.processamento.utils.limpadores import limpar_texto_druid


def classificar_area_ti(area_hectares: float) -> str:
    """Classifica o porte territorial da Terra Indígena em faixas de hectares."""
    if area_hectares >= 1_000_000:
        return "MUITO_GRANDE"
    if area_hectares >= 100_000:
        return "GRANDE"
    if area_hectares >= 10_000:
        return "MEDIA"
    return "PEQUENA" if area_hectares > 0 else "NAO_INFORMADA"


def normalizar_sim_nao(valor: object) -> str:
    """Padroniza flags booleanas textuais para `SIM`, `NAO` ou `NAO_INFORMADO`."""
    texto = limpar_texto_druid(valor)
    if texto in {"SIM", "S", "YES", "Y"}:
        return "SIM"
    if texto in {"NAO", "N", "NO"}:
        return "NAO"
    return "NAO_INFORMADO"


def classificar_regularizacao(estagio: object) -> str:
    """Agrupa estágios administrativos da FUNAI em categorias padronizadas."""
    texto = limpar_texto_druid(estagio)
    if "REGULARIZADA" in texto:
        return "REGULARIZADA"
    if "DECLARADA" in texto:
        return "DECLARADA"
    if "DELIMITADA" in texto:
        return "DELIMITADA"
    if "IDENTIFICADA" in texto or "EM ESTUDO" in texto:
        return "EM_ESTUDO_IDENTIFICACAO"
    return texto if texto != "NAO INFORMADO" else "NAO_INFORMADO"


def classificar_prioridade_funai(
    estagio_regularizacao: str,
    em_faixa_fronteira: str,
    area_hectares: float,
) -> str:
    """Define a prioridade de monitoramento socioambiental da Terra Indígena."""
    if em_faixa_fronteira == "SIM" and area_hectares >= 100_000:
        return "ALTA_PRIORIDADE"
    if estagio_regularizacao != "REGULARIZADA":
        return "ALTA_PRIORIDADE"
    if area_hectares >= 100_000:
        return "MEDIA_PRIORIDADE"
    return "MONITORAMENTO"
