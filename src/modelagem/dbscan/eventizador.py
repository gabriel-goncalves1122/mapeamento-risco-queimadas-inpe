"""
Eventização espaço-temporal de focos de incêndio via ST-DBSCAN (`EventizadorIncendios`).

Casca OO / Orquestradora (FCIS): coordena o núcleo puro em `event_aggregations.py`,
a construção de polígonos métricos via `EventGeometryBuilder` e o enriquecimento
espacial via `SpatialEngineProtocol`, emitindo payloads validados (`EventoFatoPayload`).
"""
from __future__ import annotations

import logging
import os
from typing import Any

import geopandas as gpd
import pandas as pd
import polars as pl
from shapely.geometry import Point

from src.core.config import settings
from src.core.config.constants import NOT_INFORMED, OURO_DIR, PRATA_DIR
from src.core.contracts.contracts import ExecutablePipelineStep, SpatialEngineProtocol
from src.core.domain.evento_fato_payload import EventoFatoPayload
from src.modelagem.dbscan.agregacoes_evento import (
    agregar_metricas_evento,
    clusterizar_janela_dbscan,
    gerar_fire_event_id,
    lista_ou_nao_informado,
    mais_frequente,
    preparar_dataframe_focos,
    qtd_codigos_validos,
)
from src.modelagem.dbscan.config_evento import EventoConfig
from src.modelagem.dbscan.construtor_geometria_evento import EventGeometryBuilder
from src.processamento.processamento_streaming.processadores.calculos import calcular_indices_ameaca

pd.set_option("future.no_silent_downcasting", True)

logger = logging.getLogger(__name__)


class EventizadorIncendios(ExecutablePipelineStep):
    """
    Orquestrador da eventização de anomalias térmicas (`FATO_EVENTOS_INCENDIO`).

    Depende de `SpatialEngineProtocol` (DIP / ISP) para resolver proximidade às
    infraestruturas críticas e de `EventGeometryBuilder` (SRP) para construir o
    polígono `convex_hull` em projeção policônica métrica (EPSG:5880).
    """

    COLUNAS_BRUTAS = [
        "DataHora",
        "Satelite",
        "Pais",
        "Estado",
        "Municipio",
        "Bioma",
        "DiaSemChuva",
        "Precipitacao",
        "RiscoFogo",
        "FRP",
        "Latitude",
        "Longitude",
    ]

    def __init__(
        self,
        motor_espacial: SpatialEngineProtocol | Any | None = None,
        config: EventoConfig | None = None,
        geometry_builder: EventGeometryBuilder | None = None,
    ) -> None:
        self.motor = motor_espacial
        self.config = config or EventoConfig()
        self.geometry_builder = geometry_builder or EventGeometryBuilder(
            area_buffer_km=self.config.area_buffer_km
        )

    def preparar_focos(self, df_bruto: pd.DataFrame) -> pd.DataFrame:
        """Delega a higienização vetorizada e filtragem espacial dos focos brutos."""
        return preparar_dataframe_focos(
            df_bruto,
            colunas_brutas=self.COLUNAS_BRUTAS,
            max_duration_days=self.config.max_duration_days,
        )

    def eventizar_focos(self, df_focos: pd.DataFrame) -> list[dict[str, Any]]:
        """Retorna payloads de eventos para um DataFrame bruto ou já preparado."""
        if "datahora_dt" not in df_focos.columns:
            df_focos = self.preparar_focos(df_focos)
        if df_focos.empty:
            return []

        eventos: list[dict[str, Any]] = []
        for _, grupo_janela in df_focos.groupby("janela_evento", sort=True):
            eventos.extend(self._eventizar_janela(grupo_janela))
        return eventos

    def _eventizar_janela(self, grupo_janela: pd.DataFrame) -> list[dict[str, Any]]:
        if len(grupo_janela) < self.config.min_samples:
            return []

        pontos_metricos = self.geometry_builder.pontos_metricos(grupo_janela)
        trabalho = clusterizar_janela_dbscan(
            grupo_janela=grupo_janela,
            pontos_metricos=pontos_metricos,
            eps_km=self.config.eps_km,
            eps_dias=self.config.eps_dias,
            min_samples=self.config.min_samples,
        )

        eventos: list[dict[str, Any]] = []
        for cluster_id, grupo_cluster in trabalho[trabalho["cluster_evento"] != -1].groupby("cluster_evento"):
            if len(grupo_cluster) < self.config.min_samples:
                continue
            eventos.append(self._montar_payload_evento(grupo_cluster, int(cluster_id)))
        return eventos

    @staticmethod
    def _pontos_metricos(df: pd.DataFrame) -> gpd.GeoSeries:
        return EventGeometryBuilder.pontos_metricos(df)

    def _geometria_evento(self, grupo: pd.DataFrame) -> tuple[Any, float, float, float]:
        return self.geometry_builder.construir_geometria(grupo)

    def _montar_payload_evento(self, grupo: pd.DataFrame, cluster_id: int) -> dict[str, Any]:
        grupo = grupo.sort_values("datahora_dt")
        metricas = agregar_metricas_evento(grupo)

        geom_gps, centroide_lat, centroide_lon, area_km2 = self._geometria_evento(grupo)
        path_json = self.geometry_builder.serializar_path_json(geom_gps)
        analise = self._analise_espacial_evento(grupo, centroide_lat, centroide_lon)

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
            param_eps_km=self.config.eps_km,
            param_eps_dias=self.config.eps_dias,
            param_min_samples=self.config.min_samples,
            param_max_duration_days=self.config.max_duration_days,
        )
        return payload.model_dump(mode="json")

    def _analise_espacial_evento(
        self,
        grupo: pd.DataFrame,
        lat: float,
        lon: float,
    ) -> dict[str, Any]:
        analise_centroide: dict[str, Any] = {}
        if self.motor is not None and hasattr(self.motor, "analisar_todas_ameacas"):
            analise_centroide = self.motor.analisar_todas_ameacas(lat, lon) or {}

        municipios = self._intersecoes_por_ponto(grupo, "camada_municipios")
        terras = self._intersecoes_por_ponto(grupo, "camada_funai")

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

    def _intersecoes_por_ponto(self, grupo: pd.DataFrame, nome_camada: str) -> list[str]:
        if self.motor is None:
            return []

        coords_df = grupo[["latitude", "longitude"]].drop_duplicates()
        pares = [
            (float(lat), float(lon))
            for lat, lon in zip(coords_df["latitude"].tolist(), coords_df["longitude"].tolist())
        ]

        if hasattr(self.motor, "intersecoes_camada"):
            return self.motor.intersecoes_camada(nome_camada, pares)

        if not hasattr(self.motor, nome_camada):
            return []
        camada = getattr(self.motor, nome_camada)
        codigos: list[str] = []
        for lat, lon in pares:
            resultado = camada.intersecao(Point(lon, lat))
            codigo = resultado.get("id", NOT_INFORMED)
            if codigo != NOT_INFORMED:
                codigos.append(str(codigo))
        return codigos

    def _run(
        self,
        raw_focos_path: str | None = None,
        nrows: int = 5000,
        salvar_parquet: bool = False,
    ) -> list[dict[str, Any]]:
        """Executa clusterização em lote lendo preferencialmente `fato_inpe_focos.parquet` (Prata)."""
        parquet_prata = PRATA_DIR / "focos" / "fato_inpe_focos.parquet"
        if raw_focos_path is None and parquet_prata.exists():
            lf = pl.scan_parquet(parquet_prata)
            if nrows is not None:
                lf = lf.head(nrows)
            colunas_disponiveis = [c for c in self.COLUNAS_BRUTAS if c in lf.collect_schema().names()]
            df_amostra = lf.select(colunas_disponiveis).collect().to_pandas()
            eventos = self.eventizar_focos(df_amostra)
            if salvar_parquet and eventos:
                destino = OURO_DIR / "fatos" / "fato_eventos_incendio.parquet"
                destino.parent.mkdir(parents=True, exist_ok=True)
                tmp = destino.with_suffix(".parquet.tmp")
                pl.DataFrame(eventos).write_parquet(tmp, compression="snappy")
                tmp.replace(destino)
                logger.info("Eventos Ouro salvos em %s (%d eventos).", destino, len(eventos))
            return eventos

        caminho = raw_focos_path or settings.RAW_FOCOS
        if not os.path.exists(caminho):
            logger.warning("Arquivo de focos não encontrado para eventização batch: %s", caminho)
            return []

        # Leitura lazy/multi-thread via Polars para reduzir tempo e pico de RAM em CSVs grandes
        lf = pl.scan_csv(
            caminho,
            n_rows=nrows,
            infer_schema_length=0,
            encoding=settings.CSV_ENCODING,
        )
        colunas_disponiveis = [c for c in self.COLUNAS_BRUTAS if c in lf.collect_schema().names()]
        df_amostra = lf.select(colunas_disponiveis).collect().to_pandas()
        return self.eventizar_focos(df_amostra)


def executar() -> list[dict[str, Any]]:
    """Ponto de entrada CLI e do asset `st_dbscan_fire_events`."""
    return EventizadorIncendios().execute()


__all__ = ["EventGeometryBuilder", "EventoConfig", "EventizadorIncendios", "executar"]


if __name__ == "__main__":
    executar()
