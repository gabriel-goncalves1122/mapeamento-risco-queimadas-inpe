"""Testes unitários diretos para os módulos puros extraídos na modularização."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from scripts.benchmarks.benchmark_runner.storage import escrever_readme, resolver_out_dir
from scripts.benchmarks.capacity_io import (
    parse_float,
    parse_int,
    read_csv,
    write_csv,
    write_markdown,
)
from src.modelagem.dbscan.config_evento import EventoConfig
from src.modelagem.dbscan.montagem_evento import (
    montar_analise_espacial_evento,
    montar_payload_evento,
)
from src.processamento.etl.hospitais_transformacoes import (
    classificar_atendimento,
    classificar_capacidade_saude,
    classificar_categoria_unidade,
    classificar_unidade_critica,
    limpar_coord,
    normalizar_coordenadas_dataframe,
)


def test_hospitais_taxonomia_e_limpar_coord() -> None:
    assert limpar_coord("-22,426") == -22.426
    assert limpar_coord("invalido") is None
    assert limpar_coord(None) is None

    cat = classificar_categoria_unidade("05", "HOSPITAL GERAL")
    assert cat == "HOSPITAL_URGENCIA_EMERGENCIA"
    assert classificar_unidade_critica(cat, "SIM") == "SIM"
    assert classificar_capacidade_saude(cat, "SIM") == "ALTA_CAPACIDADE"
    assert classificar_atendimento(cat, "SIM") == "CRITICO_24H"
    assert classificar_categoria_unidade("43", "FARMACIA") == "FARMACIA"


def test_normalizar_coordenadas_dataframe_filtra_zeros_e_nulos() -> None:
    df = pd.DataFrame(
        {
            "NU_LATITUDE": ["-22,426", "0", None],
            "NU_LONGITUDE": ["-45,453", "0", "-45,0"],
        }
    )
    limpo = normalizar_coordenadas_dataframe(df)
    assert len(limpo) == 1
    assert round(limpo["latitude"].iloc[0], 3) == -22.426
    assert round(limpo["longitude"].iloc[0], 3) == -45.453


def test_montar_analise_e_payload_evento_valido() -> None:
    analise = montar_analise_espacial_evento(
        analise_centroide={
            "codigo_ibge_espacial": "3132404",
            "codigo_ti": "NAO INFORMADO",
            "distancia_linha_km": 1.2,
            "linha_tensao_kv": 500.0,
        },
        municipios=["3132404", "3132404"],
        terras=[],
    )
    assert analise["fk_municipio_principal"] == "3132404"
    assert analise["codigos_ibge_interceptados"] == ["3132404"]

    dt_ini = datetime(2025, 8, 10, 12, 0, tzinfo=timezone.utc)
    dt_fim = datetime(2025, 8, 10, 18, 0, tzinfo=timezone.utc)
    metricas = {
        "data_inicio_dt": dt_ini,
        "data_fim_dt": dt_fim,
        "data_inicio": dt_ini.isoformat(),
        "data_fim": dt_fim.isoformat(),
        "pais_origem": "BRASIL",
        "fk_bioma": "CERRADO",
        "fk_satelite_sensor": "AQUA_M-T",
        "total_focos": 5,
        "duracao_horas": 6.0,
        "duracao_dias": 0.25,
        "soma_frp": 120.0,
        "media_frp": 24.0,
        "max_frp": 40.0,
        "media_risco_fogo": 0.85,
        "max_risco_fogo": 0.95,
        "media_dias_sem_chuva": 30.0,
        "media_precipitacao_mm": 0.0,
        "indice_condicao_ambiental_medio": 0.5,
        "indice_queimada_evento_medio": 0.7,
        "indice_queimada_evento_max": 0.9,
    }
    payload = montar_payload_evento(
        metricas=metricas,
        analise=analise,
        centroide_lat=-15.5,
        centroide_lon=-47.5,
        area_km2=2.5,
        path_json="[[-47.5, -15.5]]",
        cluster_id=1,
        config=EventoConfig(),
    )
    assert payload["total_focos"] == 5
    assert payload["qtd_municipios_interceptados"] == 1
    assert payload["indice_pressao_maxima"] > 0.0


def test_capacity_io_e_benchmark_storage(tmp_path: Path) -> None:
    assert parse_float("12.5") == 12.5
    assert parse_float("", default=-1.0) == -1.0
    assert parse_int("4.9") == 4
    assert parse_int("abc", default=0) == 0

    csv_path = tmp_path / "sample.csv"
    write_csv(csv_path, [{"a": "1", "b": "2"}], ["a", "b"])
    assert read_csv(csv_path) == [{"a": "1", "b": "2"}]
    assert read_csv(tmp_path / "inexistente.csv") == []

    (tmp_path / "scenario_01").mkdir()
    write_markdown(
        tmp_path,
        capacity_rows=[
            {
                "scenario": "scenario_01",
                "concurrency": 1,
                "qps": 2.0,
                "lat_p95_ms": 100.0,
                "lat_p99_ms": 150.0,
                "requests_erro": 0,
                "saturado": False,
            }
        ],
        docker_rows=[{"scenario": "scenario_01", "container": "broker", "cpu_max_percent": 50.0, "mem_max_percent": 40.0}],
        cache_rows=[],
    )
    assert (tmp_path / "capacity_comparison.md").exists()

    assert resolver_out_dir(tmp_path, "run_x") == tmp_path / "run_x"
    escrever_readme(
        tmp_path,
        records=[{"status": "OK"}],
        summary_by_concurrency=[],
        config={
            "profile": "smoke",
            "broker_url": "http://localhost:8082/druid/v2/sql",
            "queries": ["q1"],
            "concurrency_levels": [1],
            "cache_modes": ["cold"],
        },
    )
    assert "smoke" in (tmp_path / "README.md").read_text(encoding="utf-8")
