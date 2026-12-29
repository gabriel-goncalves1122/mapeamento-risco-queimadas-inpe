"""Auxiliares de leitura/escrita CSV, parsing e Markdown da comparação de capacidade."""
from __future__ import annotations

import csv
import json


def read_csv(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as fp:
        return list(csv.DictReader(fp))


def write_csv(path, rows, fieldnames):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def parse_float(value, default=0.0):
    try:
        if value in (None, ""):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def parse_int(value, default=0):
    try:
        if value in (None, ""):
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def scenario_dirs(matrix_dir):
    return sorted(path for path in matrix_dir.iterdir() if path.is_dir())


def load_config(scenario_dir):
    path = scenario_dir / "config.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_markdown(matrix_dir, capacity_rows, docker_rows, cache_rows):
    lines = [
        "# Comparacao de Capacidade Druid",
        "",
        f"- Matrix dir: `{matrix_dir}`",
        f"- Cenários: `{len(scenario_dirs(matrix_dir))}`",
        "",
        "## Capacidade por concorrencia",
        "",
        "| scenario | concurrency | qps | p95 ms | p99 ms | errors | saturated |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in capacity_rows:
        lines.append(
            "| {scenario} | {concurrency} | {qps} | {lat_p95_ms} | {lat_p99_ms} | {requests_erro} | {saturado} |".format(
                **row
            )
        )

    lines.extend(["", "## Picos Docker", "", "| scenario | container | cpu max % | mem max % |", "| --- | --- | ---: | ---: |"])
    for row in docker_rows:
        lines.append(
            "| {scenario} | {container} | {cpu_max_percent} | {mem_max_percent} |".format(**row)
        )

    top_cache = cache_rows[:10]
    lines.extend(["", "## Maiores ganhos warm-start por p95", "", "| scenario | query | ganho p95 % | cold p95 | warm p95 |", "| --- | --- | ---: | ---: | ---: |"])
    for row in top_cache:
        lines.append(
            "| {capacity_scenario_dir} | {query_id} | {p95_gain_percent} | {cold_p95_ms} | {warm_p95_ms} |".format(
                **row
            )
        )

    (matrix_dir / "capacity_comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
