"""
Eventização espaço-temporal de focos de incêndio via ST-DBSCAN (`EventizadorIncendios`).

Casca OO / Orquestradora (FCIS): coordena o núcleo puro em `agregacoes_evento.py`,
`montagem_evento.py`, a construção de polígonos métricos via `EventGeometryBuilder`
e o enriquecimento espacial via `SpatialEngineProtocol`.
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
from src.modelagem.dbscan.agregacoes_evento import (
    agregar_metricas_evento,
    clusterizar_janela_dbscan,
    preparar_dataframe_focos,
)
from src.modelagem.dbscan.config_evento import EventoConfig
from src.modelagem.dbscan.construtor_geometria_evento import EventGeometryBuilder
from src.modelagem.dbscan.montagem_evento import (
    montar_analise_espacial_evento,
    montar_payload_evento,
)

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
        return montar_payload_evento(
            metricas=metricas,
            analise=analise,
            centroide_lat=centroide_lat,
            centroide_lon=centroide_lon,
            area_km2=area_km2,
            path_json=path_json,
            cluster_id=cluster_id,
            config=self.config,
        )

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
        return montar_analise_espacial_evento(analise_centroide, municipios, terras)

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
