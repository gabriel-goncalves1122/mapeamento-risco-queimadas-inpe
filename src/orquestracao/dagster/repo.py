"""
Repositório de Software-Defined Assets (SDA) do Apache Dagster (`repo.py`).

Orquestra as classes de domínio das camadas Bronze, Silver e Gold diretamente
em memória sobre o contrato `ExecutablePipelineStep` (DIP / LSP), eliminando
overhead de subprocessos e registrando telemetria nativa no `AssetExecutionContext`.
"""
from typing import Any, Optional

from dagster import AssetExecutionContext, Definitions, asset

from src.core.contracts.contracts import ExecutablePipelineStep
from src.ingestao.extractors.ingestion_aneel import AneelArcGisExtractor
from src.ingestao.extractors.ingestion_inpe import InpeQueimadasExtractor
from src.modelagem.dbscan.eventizer import EventizadorIncendios
from src.modelagem.networkx.network_builder import SINNetworkCentralityModel
from src.processamento.etl.dim_hospitals import ETLDimHospitais
from src.processamento.etl.dim_municipalities import ETLDimMunicipios
from src.processamento.etl.dim_transmission_lines import ETLDimLinhasTransmissao
from src.processamento.etl.dim_isolated_systems import ETLDimSistemasIsolados
from src.processamento.etl.dim_substations import ETLDimSubestacoes
from src.processamento.etl.dim_federal_highways import ETLDimRodoviasFederais
from src.processamento.etl.dim_indigenous_lands import ETLDimTerrasIndigenas
from src.processamento.lookups.druid_lookup_registrar import DruidLookupRegistrar


def execute_pipeline_step(
    context: Optional[AssetExecutionContext],
    step: ExecutablePipelineStep,
) -> Any:
    """Executa uma etapa `ExecutablePipelineStep` em memória registrando progresso no Dagster."""
    if context is not None:
        context.log.info(f"Executando componente POO: {step.step_name}")
    resultado = step.execute()
    if context is not None:
        total = len(resultado) if hasattr(resultado, "__len__") and resultado is not None else "N/A"
        context.log.info(f"Componente {step.step_name} finalizado (registros/itens: {total}).")
    return resultado


@asset(group_name="dimensions", compute_kind="python")
def dim_municipios(context: AssetExecutionContext) -> Any:
    """Dimensão de Municípios em `path_json` para Druid/Superset."""
    return execute_pipeline_step(context, ETLDimMunicipios())


@asset(group_name="dimensions", compute_kind="python")
def dim_hospitais(context: AssetExecutionContext) -> Any:
    """Dimensão de Hospitais CNES enriquecida espacialmente para Druid/Superset."""
    return execute_pipeline_step(context, ETLDimHospitais())


@asset(group_name="dimensions", compute_kind="python")
def dim_terras_indigenas(context: AssetExecutionContext) -> Any:
    """Dimensão de Terras Indígenas FUNAI com interseção municipal N:M."""
    return execute_pipeline_step(context, ETLDimTerrasIndigenas())


@asset(group_name="dimensions", compute_kind="python")
def dim_rodovias_federais(context: AssetExecutionContext) -> Any:
    """Dimensão de Rodovias Federais DNIT simplificada em `path_json`."""
    return execute_pipeline_step(context, ETLDimRodoviasFederais())


@asset(group_name="bronze_ingestion", compute_kind="python")
def inpe_queimadas_data(context: AssetExecutionContext) -> Any:
    """Extrai focos de calor diários do repositório aberto do INPE/COIDS."""
    return execute_pipeline_step(context, InpeQueimadasExtractor())


@asset(group_name="infra_ons", compute_kind="python")
def aneel_ons_data(context: AssetExecutionContext) -> Any:
    """Extrai malhas de transmissão, subestações e sistemas isolados via ArcGIS REST da ANEEL."""
    return execute_pipeline_step(context, AneelArcGisExtractor())


@asset(deps=[aneel_ons_data], group_name="infra_ons", compute_kind="python")
def dim_linhas_transmissao(context: AssetExecutionContext) -> Any:
    """Processa linhas de transmissão ONS."""
    return execute_pipeline_step(context, ETLDimLinhasTransmissao())


@asset(deps=[aneel_ons_data], group_name="infra_ons", compute_kind="python")
def dim_subestacoes(context: AssetExecutionContext) -> Any:
    """Processa subestações ONS com enriquecimento municipal."""
    return execute_pipeline_step(context, ETLDimSubestacoes())


@asset(deps=[aneel_ons_data], group_name="infra_ons", compute_kind="python")
def dim_sistemas_isolados(context: AssetExecutionContext) -> Any:
    """Processa sistemas isolados ONS na Amazônia Legal."""
    return execute_pipeline_step(context, ETLDimSistemasIsolados())


@asset(deps=[dim_linhas_transmissao, dim_subestacoes], group_name="science_models", compute_kind="networkx")
def network_centrality_model(context: AssetExecutionContext) -> Any:
    """Calcula Betweenness Centrality e Risco em Cascata usando NetworkX."""
    return execute_pipeline_step(context, SINNetworkCentralityModel())


@asset(group_name="science_models", compute_kind="scikit-learn")
def st_dbscan_fire_events(context: AssetExecutionContext) -> Any:
    """Agrupa focos isolados em Eventos Dinâmicos de Incêndio (Convex Hull ST-DBSCAN)."""
    return execute_pipeline_step(context, EventizadorIncendios())


@asset(
    deps=[
        dim_municipios,
        dim_hospitais,
        dim_terras_indigenas,
        dim_linhas_transmissao,
        dim_subestacoes,
        dim_sistemas_isolados,
        dim_rodovias_federais,
    ],
    group_name="druid_sync",
    compute_kind="apache_druid",
)
def druid_lookups(context: AssetExecutionContext) -> Any:
    """Registra mapas de lookups URI em memória no Apache Druid Coordinator."""
    return execute_pipeline_step(context, DruidLookupRegistrar())


def build_druid_lookup_registrar(**kwargs: Any) -> DruidLookupRegistrar:
    """Instancia `DruidLookupRegistrar` para retrocompatibilidade com testes e orquestrações customizadas."""
    return DruidLookupRegistrar(**kwargs)


defs = Definitions(
    assets=[
        inpe_queimadas_data,
        dim_municipios,
        dim_hospitais,
        dim_terras_indigenas,
        aneel_ons_data,
        dim_linhas_transmissao,
        dim_rodovias_federais,
        dim_subestacoes,
        dim_sistemas_isolados,
        network_centrality_model,
        st_dbscan_fire_events,
        druid_lookups,
    ],
)
