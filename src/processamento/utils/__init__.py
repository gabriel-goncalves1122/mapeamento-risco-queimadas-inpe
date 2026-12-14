"""Façade de funções puras e serviços da Camada Silver."""
from src.processamento.utils.base import BaseETL
from src.processamento.utils.cleaners import (
    gerar_chave_join,
    limpar_numero,
    limpar_texto_druid,
    limpar_valor_numerico,
    limpar_valor_numerico_nullable,
    limpar_wkt,
)
from src.processamento.utils.df_helpers import coordenada_valida, salvar_csv
from src.processamento.utils.geo_helpers import (
    GeometryService,
    PathJsonCodec,
    adicionar_centroides,
    arredondar_coord,
    corrigir_geometria_invalida,
    garantir_crs_4326,
    geometry_para_path_json,
    is_coordenada_valida_brasil,
    limpar_linestring_geometry,
    normalizar_par_coordenadas,
    path_json_para_geometry,
    remover_consecutivos_duplicados,
    remover_repeticoes_periodicas,
)
from src.processamento.utils.keys import (
    DimensionalKeyNormalizer,
    codigo_informado,
    normalizar_codigo_cnes,
    normalizar_codigo_ibge,
    normalizar_codigo_ibge_7digitos,
    normalizar_codigo_ti,
    normalizar_localidade,
    normalizar_uf,
)
from src.processamento.utils.spatial_dimensions import (
    SpatialDimensionRepository,
    carregar_municipios_geo,
    carregar_terras_indigenas_geo,
    limpar_geometria,
)
from src.processamento.utils.string_helpers import (
    extrair_popup_valor,
    extrair_uf_nome_linha,
    extrair_uf_popup,
    limpar_codigo,
)

__all__ = [
    # Serviços de infraestrutura e normalização
    "BaseETL",
    "GeometryService",
    "PathJsonCodec",
    "DimensionalKeyNormalizer",
    "SpatialDimensionRepository",
    # Funções puras
    "gerar_chave_join",
    "limpar_numero",
    "limpar_texto_druid",
    "limpar_valor_numerico",
    "limpar_valor_numerico_nullable",
    "limpar_wkt",
    "coordenada_valida",
    "salvar_csv",
    "adicionar_centroides",
    "arredondar_coord",
    "corrigir_geometria_invalida",
    "garantir_crs_4326",
    "geometry_para_path_json",
    "path_json_para_geometry",
    "is_coordenada_valida_brasil",
    "limpar_linestring_geometry",
    "normalizar_par_coordenadas",
    "remover_consecutivos_duplicados",
    "remover_repeticoes_periodicas",
    "codigo_informado",
    "normalizar_codigo_cnes",
    "normalizar_codigo_ibge",
    "normalizar_codigo_ibge_7digitos",
    "normalizar_codigo_ti",
    "normalizar_localidade",
    "normalizar_uf",
    "carregar_municipios_geo",
    "carregar_terras_indigenas_geo",
    "limpar_geometria",
    "extrair_popup_valor",
    "extrair_uf_nome_linha",
    "extrair_uf_popup",
    "limpar_codigo",
]
