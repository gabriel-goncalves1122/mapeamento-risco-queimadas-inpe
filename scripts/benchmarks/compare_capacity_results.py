"""
Consolida resultados da matriz de capacidade do Druid.

Entrada esperada:
data/results/performance/druid_capacity/<timestamp>/<scenario>/*.csv
"""
import argparse
from pathlib import Path

from scripts.benchmarks.capacity_io import (
    load_config,
    parse_float,
    parse_int,
    read_csv,
    scenario_dirs,
    write_csv,
    write_markdown,
)
from scripts.benchmarks.capacity_metadata import DEFAULT_MATRIX_ROOT


def build_capacity_comparison(matrix_dir):
    rows = []
    for scenario_dir in scenario_dirs(matrix_dir):
        config = load_config(scenario_dir)
        for row in read_csv(scenario_dir / "summary_by_concurrency.csv"):
            rows.append(
                {
                    "scenario": scenario_dir.name,
                    "profile": row.get("profile", config.get("profile", "")),
                    "concurrency": row.get("concurrency"),
                    "requests_total": row.get("requests_total"),
                    "requests_erro": row.get("requests_erro"),
                    "error_rate_percent": row.get("error_rate_percent"),
                    "qps": row.get("qps"),
                    "lat_avg_ms": row.get("lat_avg_ms"),
                    "lat_p50_ms": row.get("lat_p50_ms"),
                    "lat_p90_ms": row.get("lat_p90_ms"),
                    "lat_p95_ms": row.get("lat_p95_ms"),
                    "lat_p99_ms": row.get("lat_p99_ms"),
                    "lat_max_ms": row.get("lat_max_ms"),
                    "bytes_retornados_total": row.get("bytes_retornados_total"),
                    "saturado": row.get("saturado"),
                }
            )
    return rows


def build_query_hotspots(matrix_dir, limit=50):
    rows = []
    for scenario_dir in scenario_dirs(matrix_dir):
        for row in read_csv(scenario_dir / "summary_by_query.csv"):
            rows.append(
                {
                    "scenario": scenario_dir.name,
                    "profile": row.get("profile"),
                    "query_id": row.get("query_id"),
                    "cache_mode": row.get("cache_mode"),
                    "requests_total": row.get("requests_total"),
                    "requests_erro": row.get("requests_erro"),
                    "error_rate_percent": row.get("error_rate_percent"),
                    "lat_avg_ms": row.get("lat_avg_ms"),
                    "lat_p95_ms": row.get("lat_p95_ms"),
                    "lat_p99_ms": row.get("lat_p99_ms"),
                    "qps": row.get("qps"),
                }
            )
    rows.sort(key=lambda item: parse_float(item.get("lat_p95_ms")), reverse=True)
    return rows[:limit]


def build_cache_gain(matrix_dir):
    rows = []
    for scenario_dir in scenario_dirs(matrix_dir):
        for row in read_csv(scenario_dir / "cache_gain_by_query.csv"):
            item = {
                "capacity_scenario_dir": scenario_dir.name,
                "profile": row.get("profile"),
                "capacity_scenario": row.get("capacity_scenario"),
                "query_scenario": row.get("scenario"),
                "query_id": row.get("query_id"),
                "requests_cold": row.get("requests_cold"),
                "requests_warm": row.get("requests_warm"),
                "cold_avg_ms": row.get("cold_avg_ms"),
                "warm_avg_ms": row.get("warm_avg_ms"),
                "avg_gain_percent": row.get("avg_gain_percent"),
                "cold_p95_ms": row.get("cold_p95_ms"),
                "warm_p95_ms": row.get("warm_p95_ms"),
                "p95_gain_percent": row.get("p95_gain_percent"),
                "cold_error_rate_percent": row.get("cold_error_rate_percent"),
                "warm_error_rate_percent": row.get("warm_error_rate_percent"),
            }
            rows.append(item)
    rows.sort(key=lambda item: parse_float(item.get("p95_gain_percent")), reverse=True)
    return rows


def build_docker_peaks(matrix_dir):
    groups = {}
    for scenario_dir in scenario_dirs(matrix_dir):
        for row in read_csv(scenario_dir / "docker_stats.csv"):
            if row.get("status") != "OK":
                continue
            key = (scenario_dir.name, row.get("container"))
            groups.setdefault(key, {"cpu": [], "mem": []})
            groups[key]["cpu"].append(parse_float(row.get("cpu_percent")))
            groups[key]["mem"].append(parse_float(row.get("mem_percent")))

    output = []
    for (scenario, container), values in sorted(groups.items()):
        cpu_values = values["cpu"]
        mem_values = values["mem"]
        output.append(
            {
                "scenario": scenario,
                "container": container,
                "samples": len(cpu_values),
                "cpu_avg_percent": round(sum(cpu_values) / len(cpu_values), 3) if cpu_values else "",
                "cpu_max_percent": round(max(cpu_values), 3) if cpu_values else "",
                "mem_avg_percent": round(sum(mem_values) / len(mem_values), 3) if mem_values else "",
                "mem_max_percent": round(max(mem_values), 3) if mem_values else "",
            }
        )
    return output


def consolidate(matrix_dir):
    capacity_rows = build_capacity_comparison(matrix_dir)
    hotspot_rows = build_query_hotspots(matrix_dir)
    docker_rows = build_docker_peaks(matrix_dir)
    cache_rows = build_cache_gain(matrix_dir)

    write_csv(
        matrix_dir / "capacity_comparison.csv",
        capacity_rows,
        [
            "scenario", "profile", "concurrency", "requests_total", "requests_erro",
            "error_rate_percent", "qps", "lat_avg_ms", "lat_p50_ms", "lat_p90_ms",
            "lat_p95_ms", "lat_p99_ms", "lat_max_ms", "bytes_retornados_total", "saturado",
        ],
    )
    write_csv(
        matrix_dir / "query_hotspots.csv",
        hotspot_rows,
        [
            "scenario", "profile", "query_id", "cache_mode", "requests_total",
            "requests_erro", "error_rate_percent", "lat_avg_ms", "lat_p95_ms", "lat_p99_ms", "qps",
        ],
    )
    write_csv(
        matrix_dir / "docker_peaks.csv",
        docker_rows,
        [
            "scenario", "container", "samples", "cpu_avg_percent",
            "cpu_max_percent", "mem_avg_percent", "mem_max_percent",
        ],
    )
    write_csv(
        matrix_dir / "cache_gain_by_query.csv",
        cache_rows,
        [
            "capacity_scenario_dir", "profile", "capacity_scenario", "query_scenario",
            "query_id", "requests_cold", "requests_warm", "cold_avg_ms", "warm_avg_ms",
            "avg_gain_percent", "cold_p95_ms", "warm_p95_ms", "p95_gain_percent",
            "cold_error_rate_percent", "warm_error_rate_percent",
        ],
    )
    write_markdown(matrix_dir, capacity_rows, docker_rows, cache_rows)
    return {
        "capacity": capacity_rows,
        "hotspots": hotspot_rows,
        "docker": docker_rows,
        "cache": cache_rows,
    }


def parse_args():
    parser = argparse.ArgumentParser(description="Consolida benchmarks de cenarios de capacidade.")
    parser.add_argument("--matrix-dir", type=Path, required=True)
    return parser.parse_args()


def main():
    args = parse_args()
    if not args.matrix_dir.exists():
        print(f"Diretorio nao encontrado: {args.matrix_dir}")
        return 1
    result = consolidate(args.matrix_dir)
    print(
        "Comparacao consolidada: "
        f"{len(result['capacity'])} linhas de capacidade, "
        f"{len(result['hotspots'])} hotspots, "
        f"{len(result['docker'])} picos docker."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
