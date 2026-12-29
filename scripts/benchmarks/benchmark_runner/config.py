"""Constantes, perfis de carga e schemas CSV do runner de benchmark Druid."""
from __future__ import annotations

from src.core.config.constants import PROJECT_ROOT

DEFAULT_SQL_DIR = PROJECT_ROOT / "scripts" / "sql" / "performance"
DEFAULT_OUT_ROOT = PROJECT_ROOT / "data" / "results" / "performance" / "druid_benchmark"
DEFAULT_BROKER_URL = "http://localhost:8082/druid/v2/sql"
DEFAULT_COORDINATOR_URL = "http://localhost:8081"

DEFAULT_CONTAINERS = (
    "broker",
    "historical",
    "coordinator",
    "middlemanager",
    "router",
    "postgres",
)

FORBIDDEN_REFERENCES = (
    "dim_rel_",
    "queimadas_focos_calor",
)

FORBIDDEN_COMMANDS = (
    "alter",
    "create",
    "delete",
    "drop",
    "insert",
    "kill",
    "load",
    "replace",
    "truncate",
    "update",
)

PROFILE_CONFIGS = {
    "smoke": {
        "concurrency_levels": [1],
        "rounds": 1,
        "cache_modes": ["cold"],
        "duration_seconds": 0,
        "stop_on_saturation": False,
        "max_p95_ms": 10000.0,
        "max_error_rate": 5.0,
    },
    "baseline": {
        "concurrency_levels": [1, 2, 4],
        "rounds": 1,
        "cache_modes": ["cold", "warm"],
        "duration_seconds": 0,
        "stop_on_saturation": True,
        "max_p95_ms": 10000.0,
        "max_error_rate": 5.0,
    },
    "stress": {
        "concurrency_levels": [1, 2, 4, 8, 16],
        "rounds": 3,
        "cache_modes": ["cold", "warm"],
        "duration_seconds": 0,
        "stop_on_saturation": True,
        "max_p95_ms": 15000.0,
        "max_error_rate": 10.0,
    },
    "soak": {
        "concurrency_levels": [4],
        "rounds": 1,
        "cache_modes": ["warm"],
        "duration_seconds": 300,
        "stop_on_saturation": True,
        "max_p95_ms": 15000.0,
        "max_error_rate": 10.0,
    },
    "breaker": {
        "concurrency_levels": [1, 2, 4, 8, 16, 32, 64],
        "rounds": 3,
        "cache_modes": ["cold", "warm"],
        "duration_seconds": 0,
        "stop_on_saturation": False,
        "max_p95_ms": 30000.0,
        "max_error_rate": 25.0,
    },
}

RAW_FIELDS = [
    "profile",
    "capacity_scenario",
    "concurrency",
    "round",
    "cache_mode",
    "scenario",
    "query_id",
    "query_name",
    "query_file",
    "status",
    "latencia_ms",
    "linhas_retornadas",
    "bytes_retornados",
    "started_at",
    "ended_at",
    "started_epoch",
    "ended_epoch",
    "erro",
]

SUMMARY_CONCURRENCY_FIELDS = [
    "profile",
    "capacity_scenario",
    "concurrency",
    "requests_total",
    "requests_ok",
    "requests_erro",
    "error_rate_percent",
    "duration_s",
    "qps",
    "lat_min_ms",
    "lat_avg_ms",
    "lat_p50_ms",
    "lat_p90_ms",
    "lat_p95_ms",
    "lat_p99_ms",
    "lat_max_ms",
    "linhas_retornadas_total",
    "bytes_retornados_total",
    "saturado",
]

SUMMARY_QUERY_FIELDS = [
    "profile",
    "capacity_scenario",
    "scenario",
    "query_id",
    "cache_mode",
    "requests_total",
    "requests_ok",
    "requests_erro",
    "error_rate_percent",
    "duration_s",
    "qps",
    "lat_min_ms",
    "lat_avg_ms",
    "lat_p50_ms",
    "lat_p90_ms",
    "lat_p95_ms",
    "lat_p99_ms",
    "lat_max_ms",
    "linhas_retornadas_total",
    "bytes_retornados_total",
    "saturado",
]

DOCKER_FIELDS = [
    "timestamp",
    "concurrency",
    "container",
    "status",
    "cpu_percent",
    "mem_usage",
    "mem_percent",
    "net_io",
    "block_io",
    "erro",
]

DRUID_SEGMENT_FIELDS = [
    "datasource",
    "segmentos",
    "linhas",
    "tamanho_bytes",
]

CACHE_GAIN_FIELDS = [
    "profile",
    "capacity_scenario",
    "scenario",
    "query_id",
    "requests_cold",
    "requests_warm",
    "cold_avg_ms",
    "warm_avg_ms",
    "avg_gain_percent",
    "cold_p95_ms",
    "warm_p95_ms",
    "p95_gain_percent",
    "cold_error_rate_percent",
    "warm_error_rate_percent",
]
