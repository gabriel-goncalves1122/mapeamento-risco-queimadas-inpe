"""
Testes unitários dos extratores Bronze (IBGE, FUNAI, DNIT e CNES).

Valida transformações puras de schema (Functional Core) e persistência atômica
com clientes HTTP/leitores injetados em memória (DIP).
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from unittest.mock import MagicMock

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString

from src.ingestao.extratores.extrator_cnes import (
    CnesHospitaisExtractor,
    normalizar_estabelecimentos_cnes_polars,
    transformar_municipios_cnes,
    transformar_tipos_unidade_cnes,
)
from src.ingestao.extratores.extrator_dnit import (
    DnitRodoviasExtractor,
    normalizar_colunas_dnit,
    selecionar_ultimo_zip_snv,
)
from src.ingestao.extratores.extrator_funai import (
    FunaiTerrasIndigenasExtractor,
    transformar_wfs_funai,
)
from src.ingestao.extratores.extrator_ibge import (
    IbgeMunicipiosExtractor,
    combinar_malha_localidades,
)


def test_ibge_extractor_combina_malha_e_localidades(tmp_path: Path) -> None:
    malha = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"codarea": "3132404"},
                "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
            }
        ],
    }
    localidades = [{"id": 3132404, "nome": "Itajubá"}]

    combinado = combinar_malha_localidades(malha, localidades)
    assert combinado["features"][0]["properties"]["id"] == "3132404"
    assert combinado["features"][0]["properties"]["name"] == "Itajubá"

    resp_malha = MagicMock(status_code=200)
    resp_malha.json.return_value = malha
    resp_loc = MagicMock(status_code=200)
    resp_loc.json.return_value = localidades

    client = MagicMock()
    client.get.side_effect = [resp_malha, resp_loc]

    destino = IbgeMunicipiosExtractor(output_dir=tmp_path, http_client=client).execute()
    assert destino.exists()
    assert (tmp_path / "proveniencia.jsonl").exists()
    salvo = json.loads(destino.read_text(encoding="utf-8"))
    assert salvo["features"][0]["properties"]["name"] == "Itajubá"


def test_funai_extractor_mapeia_wfs_para_geojson_e_csv(tmp_path: Path) -> None:
    wfs_payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "co_funai": "1234",
                    "no_ti": "TI Teste",
                    "no_grupo_etnico": "Guarani",
                    "no_municipio": "Itajubá",
                    "sg_uf": "MG",
                    "nu_area_ha": 1500.5,
                    "ds_fase_ti": "Regularizada",
                    "ds_modalidade": "Tradicional",
                    "ds_cr": "CR Sul",
                    "st_faixa_fronteira": "Não",
                },
                "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
            }
        ],
    }

    geojson_out, df_csv = transformar_wfs_funai(wfs_payload)
    assert geojson_out["features"][0]["properties"]["codigo_ti"] == "1234"
    assert df_csv.loc[0, "terrai_codigo"] == "1234"
    assert df_csv.loc[0, "terrai_nome"] == "TI Teste"

    resp = MagicMock(status_code=200)
    resp.json.return_value = wfs_payload
    client = MagicMock()
    client.get.return_value = resp

    saidas = FunaiTerrasIndigenasExtractor(output_dir=tmp_path, http_client=client).execute()
    assert saidas["geojson"].exists()
    assert saidas["csv"].exists()
    assert (tmp_path / "proveniencia.jsonl").exists()


def test_dnit_extractor_seleciona_ultimo_zip_e_gera_geojson(tmp_path: Path) -> None:
    xml_propfind = (
        "<d:multistatus>"
        "<d:response><d:href>/webdav/202501A.zip</d:href></d:response>"
        "<d:response><d:href>/webdav/202610A.zip</d:href></d:response>"
        "</d:multistatus>"
    )
    assert selecionar_ultimo_zip_snv(xml_propfind) == "202610A.zip"

    gdf_fake = gpd.GeoDataFrame(
        {"VL_BR": ["116"], "DS_JURISDI": ["Federal"], "geometry": [LineString([(0, 0), (1, 1)])]},
        crs="EPSG:4326",
    )
    gdf_norm = normalizar_colunas_dnit(gdf_fake)
    assert "vl_br" in gdf_norm.columns

    resp_prop = MagicMock(status_code=207, text=xml_propfind)
    resp_zip = MagicMock(status_code=200)
    resp_zip.iter_content.return_value = [b"PK_FAKE_ZIP"]

    client = MagicMock()
    client.request.return_value = resp_prop
    client.get.return_value = resp_zip

    destino = DnitRodoviasExtractor(
        output_dir=tmp_path,
        http_client=client,
        gdf_reader=lambda _path: gdf_fake,
    ).execute()
    assert destino.exists()
    assert (tmp_path / "proveniencia.jsonl").exists()


def test_cnes_extractor_normaliza_schemas_e_extrai_zip(tmp_path: Path) -> None:
    df_tipos = transformar_tipos_unidade_cnes(
        {"tipos_unidade": [{"codigo_tipo_unidade": 5, "descricao_tipo_unidade": "HOSPITAL GERAL"}]}
    )
    assert df_tipos.loc[0, "CO_TIPO_UNIDADE"] == "05"

    df_muni = transformar_municipios_cnes(
        [{"id": 3132404, "nome": "Itajubá", "microrregiao": {"mesorregiao": {"UF": {"sigla": "MG"}}}}]
    )
    assert df_muni.loc[0, "CO_MUNICIPIO"] == "313240"
    assert df_muni.loc[0, "CO_SIGLA_ESTADO"] == "MG"

    raw_csv = tmp_path / "raw.csv"
    raw_csv.write_text(
        "CO_CNES;NO_FANTASIA;CO_IBGE;TP_UNIDADE;NU_LATITUDE;NU_LONGITUDE;CO_TURNO_ATENDIMENTO;DS_TURNO_ATENDIMENTO\n"
        "0001234;HOSP TESTE;313240;05;-22.4;-45.4;06;ATENDIMENTO CONTINUO DE 24 HORAS\n",
        encoding="latin-1",
    )
    norm_csv = tmp_path / "norm.csv"
    qtd = normalizar_estabelecimentos_cnes_polars(raw_csv, norm_csv)
    assert qtd == 1
    df_lido = pd.read_csv(norm_csv, sep=";", dtype=str)
    assert df_lido.loc[0, "CO_MUNICIPIO_GESTOR"] == "313240"
    assert df_lido.loc[0, "TP_ESTAB_SEMPRE_ABERTO"] == "S"

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("cnes_estabelecimentos.csv", raw_csv.read_bytes())

    resp_tipos = MagicMock(status_code=200)
    resp_tipos.json.return_value = {"tipos_unidade": [{"codigo_tipo_unidade": 5, "descricao_tipo_unidade": "HOSPITAL"}]}
    resp_muni = MagicMock(status_code=200)
    resp_muni.json.return_value = [{"id": 3132404, "nome": "Itajuba", "microrregiao": {"mesorregiao": {"UF": {"sigla": "MG"}}}}]
    resp_zip = MagicMock(status_code=200)
    resp_zip.iter_content.return_value = [buf.getvalue()]

    client = MagicMock()
    client.get.side_effect = [resp_tipos, resp_muni, resp_zip]

    saidas = CnesHospitaisExtractor(output_dir=tmp_path / "cnes", http_client=client).execute()
    assert saidas["estabelecimentos"].exists()
    assert saidas["tipos"].exists()
    assert saidas["municipios"].exists()
    assert (tmp_path / "cnes" / "proveniencia.jsonl").exists()
