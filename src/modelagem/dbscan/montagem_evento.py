"""
Montagem pura de análise espacial e payload validado (`EventoFatoPayload`).

Funções sem estado (Functional Core) extraídas de `eventizador.py` para isolar a
construção do contrato Snowflake das etapas de clusterização e I/O.
"""
from __future__ import annotations

from typing import Any

from src.core.config.constants import NOT_INFORMED
from src.core.domain.evento_fato_payload import EventoFatoPayload
from src.modelagem.dbscan.agregacoes_evento import (
    gerar_fire_event_id,
    lista_ou_nao_informado,
    mais_frequente,
    qtd_codigos_validos,
)
from src.modelagem.dbscan.config_evento import EventoConfig
from src.processamento.processamento_streaming.processadores.calculos import calcular_indices_ameaca


def montar_analise_espacial_evento(
    analise_centroide: dict[str, Any],
    municipios: list[str],
    terras: list[str],
) -> dict[str, Any]:
    """Consolida as FKs e distâncias espaciais de um evento de incêndio."""
    municipio_principal = mais_frequente(
        municipios,
        analise_centroide.get("codigo_ibge_espacial", NOT_INFORMED),
    )
    terra_principal = mais_frequente(
        terras,
        analise_centroide.get("codigo_ti", NOT_INFORMED),
    )

    return {
        "fk_municipio_principal": municipio_principal,
        "codigos_ibge_interceptados": lista_ou_nao_informado(municipios, municipio_principal),
        "fk_terra_indigena": terra_principal,
        "codigos_ti_interceptadas": lista_ou_nao_informado(terras, terra_principal),
        "fk_terra_indigena_proxima": analise_centroide.get("codigo_ti_proxima", NOT_INFORMED),
        "fk_trecho_rodoviario": analise_centroide.get("id_trecho_rodoviario", NOT_INFORMED),
        "fk_linha_transmissao": analise_centroide.get("id_linha_transmissao", NOT_INFORMED),
        "fk_subestacao": analise_centroide.get("id_subestacao", NOT_INFORMED),
        "fk_sistema_isolado": analise_centroide.get("id_sistema_isolado", NOT_INFORMED),
        "fk_hospital": analise_centroide.get("codigo_cnes_prox", NOT_INFORMED),
        "distancia_rodovia_km": analise_centroide.get("distancia_rodovia_km"),
        "distancia_linha_km": analise_centroide.get("distancia_linha_km"),
        "distancia_subestacao_km": analise_centroide.get("distancia_subestacao_km"),
        "distancia_sistema_isolado_km": analise_centroide.get("distancia_sistema_isolado_km"),
        "distancia_hospital_km": analise_centroide.get("distancia_hospital_km"),
        "distancia_terra_indigena_km": analise_centroide.get("distancia_terra_indigena_km"),
        "linha_tensao_kv": analise_centroide.get("linha_tensao_kv"),
        "subestacao_capacidade_mw": analise_centroide.get("subestacao_capacidade_mw"),
    }


def montar_payload_evento(
    metricas: dict[str, Any],
    analise: dict[str, Any],
    centroide_lat: float,
    centroide_lon: float,
    area_km2: float,
    path_json: str,
    cluster_id: int,
    config: EventoConfig,
) -> dict[str, Any]:
    """Calcula índices de ameaça e valida o payload Snowflake `EventoFatoPayload`."""
    indices = calcular_indices_ameaca(
        frp=metricas["soma_frp"],
        risco=metricas["max_risco_fogo"],
        dist_rodovia=analise.get("distancia_rodovia_km"),
        dist_linha=analise.get("distancia_linha_km"),
        dist_sub=analise.get("distancia_subestacao_km"),
        dist_sis=analise.get("distancia_sistema_isolado_km"),
        dist_hosp=analise.get("distancia_hospital_km"),
        dist_ti=analise.get("distancia_terra_indigena_km"),
        tensao_kv=analise.get("linha_tensao_kv"),
        capac_mw=analise.get("subestacao_capacidade_mw"),
    )
    indice_pressao_maxima = max(indices.values()) if indices else 0.0

    fire_event_id = gerar_fire_event_id(
        data_inicio=metricas["data_inicio_dt"],
        data_fim=metricas["data_fim_dt"],
        cluster_id=cluster_id,
        lat=centroide_lat,
        lon=centroide_lon,
        total_focos=metricas["total_focos"],
    )

    payload = EventoFatoPayload(
        fire_event_id=fire_event_id,
        data_inicio=metricas["data_inicio"],
        data_fim=metricas["data_fim"],
        pais_origem=metricas["pais_origem"],
        fk_bioma=metricas["fk_bioma"],
        fk_satelite_sensor=metricas["fk_satelite_sensor"],
        fk_municipio_principal=analise["fk_municipio_principal"],
        codigos_ibge_interceptados=analise["codigos_ibge_interceptados"],
        qtd_municipios_interceptados=qtd_codigos_validos(analise["codigos_ibge_interceptados"]),
        fk_terra_indigena=analise["fk_terra_indigena"],
        codigos_ti_interceptadas=analise["codigos_ti_interceptadas"],
        qtd_terras_indigenas_interceptadas=qtd_codigos_validos(analise["codigos_ti_interceptadas"]),
        fk_terra_indigena_proxima=analise["fk_terra_indigena_proxima"],
        fk_trecho_rodoviario=analise["fk_trecho_rodoviario"],
        fk_linha_transmissao=analise["fk_linha_transmissao"],
        fk_subestacao=analise["fk_subestacao"],
        fk_sistema_isolado=analise["fk_sistema_isolado"],
        fk_hospital=analise["fk_hospital"],
        latitude_centroide=round(centroide_lat, 6),
        longitude_centroide=round(centroide_lon, 6),
        path_json=path_json,
        total_focos=metricas["total_focos"],
        duracao_horas=metricas["duracao_horas"],
        duracao_dias=metricas["duracao_dias"],
        area_evento_km2=area_km2,
        soma_frp=metricas["soma_frp"],
        media_frp=metricas["media_frp"],
        max_frp=metricas["max_frp"],
        media_risco_fogo=metricas["media_risco_fogo"],
        max_risco_fogo=metricas["max_risco_fogo"],
        media_dias_sem_chuva=metricas["media_dias_sem_chuva"],
        media_precipitacao_mm=metricas["media_precipitacao_mm"],
        indice_condicao_ambiental_medio=metricas["indice_condicao_ambiental_medio"],
        indice_queimada_evento_medio=metricas["indice_queimada_evento_medio"],
        indice_queimada_evento_max=metricas["indice_queimada_evento_max"],
        distancia_rodovia_km=analise.get("distancia_rodovia_km"),
        distancia_linha_km=analise.get("distancia_linha_km"),
        distancia_subestacao_km=analise.get("distancia_subestacao_km"),
        distancia_sistema_isolado_km=analise.get("distancia_sistema_isolado_km"),
        distancia_hospital_km=analise.get("distancia_hospital_km"),
        distancia_terra_indigena_km=analise.get("distancia_terra_indigena_km"),
        indice_ameaca_rodovia=indices["indice_ameaca_rodovia"],
        indice_ameaca_linha=indices["indice_ameaca_linha"],
        indice_ameaca_subestacao=indices["indice_ameaca_subestacao"],
        indice_ameaca_sistema_isolado=indices["indice_ameaca_sistema_isolado"],
        indice_pressao_saude=indices["indice_pressao_saude"],
        indice_pressao_terra_indigena=indices["indice_pressao_terra_indigena"],
        indice_pressao_maxima=round(indice_pressao_maxima, 6),
        param_eps_km=config.eps_km,
        param_eps_dias=config.eps_dias,
        param_min_samples=config.min_samples,
        param_max_duration_days=config.max_duration_days,
    )
    return payload.model_dump(mode="json")
