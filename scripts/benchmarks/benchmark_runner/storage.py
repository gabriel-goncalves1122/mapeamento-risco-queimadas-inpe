"""Persistência de resultados CSV/JSON e README do runner de benchmark Druid."""
from __future__ import annotations

import csv
import json
from datetime import datetime

from .config import (
    CACHE_GAIN_FIELDS,
    DOCKER_FIELDS,
    DRUID_SEGMENT_FIELDS,
    RAW_FIELDS,
    SUMMARY_CONCURRENCY_FIELDS,
    SUMMARY_QUERY_FIELDS,
)
from .stats import calcular_ganho_cache, primeiro_ponto_saturacao, summarizar_registros


def write_csv(path, rows, fieldnames):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def resolver_out_dir(out_root, run_id):
    if run_id:
        return out_root / run_id
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return out_root / timestamp


def escrever_readme(out_dir, records, summary_by_concurrency, config, cache_gain_by_query=None):
    total = len(records)
    erros = sum(1 for record in records if record["status"] != "OK")
    saturacao = primeiro_ponto_saturacao(summary_by_concurrency)
    ganhos_validos = [
        float(row["p95_gain_percent"])
        for row in (cache_gain_by_query or [])
        if row.get("p95_gain_percent") is not None
    ]
    linhas = [
        "# Druid Benchmark Results",
        "",
        f"- Profile: `{config['profile']}`",
        f"- Capacity scenario: `{config.get('capacity_scenario', 'manual')}`",
        f"- Broker URL: `{config['broker_url']}`",
        f"- Total requests: `{total}`",
        f"- Errors: `{erros}`",
        f"- Query count: `{len(config['queries'])}`",
        f"- Concurrency levels: `{config['concurrency_levels']}`",
        f"- Cache modes: `{config['cache_modes']}`",
    ]
    if saturacao:
        linhas.append(
            "- First saturation: concurrency `{}` with p95 `{}` ms and error rate `{}%`".format(
                saturacao["concurrency"],
                saturacao["lat_p95_ms"],
                saturacao["error_rate_percent"],
            )
        )
    else:
        linhas.append("- First saturation: not detected")
    if ganhos_validos:
        linhas.append(f"- Average p95 cache gain: `{round(sum(ganhos_validos) / len(ganhos_validos), 3)}%`")

    linhas.extend(
        [
            "",
            "## Files",
            "",
            "- `raw_requests.csv`",
            "- `raw_requests_cold.csv`",
            "- `raw_requests_warm.csv`",
            "- `summary_by_query.csv`",
            "- `summary_by_query_cold.csv`",
            "- `summary_by_query_warm.csv`",
            "- `summary_by_concurrency.csv`",
            "- `summary_by_concurrency_cold.csv`",
            "- `summary_by_concurrency_warm.csv`",
            "- `cache_gain_by_query.csv`",
            "- `docker_stats.csv`",
            "- `druid_segments.csv`",
            "- `loadstatus.json`",
            "- `errors.csv`",
            "- `config.json`",
        ]
    )
    (out_dir / "README.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")


def salvar_resultados(
    out_dir,
    records,
    docker_rows,
    config,
    max_p95_ms,
    max_error_rate,
    druid_segments=None,
    loadstatus=None,
):
    out_dir.mkdir(parents=True, exist_ok=True)
    summary_by_concurrency = summarizar_registros(
        records,
        ["profile", "capacity_scenario", "concurrency"],
        max_p95_ms,
        max_error_rate,
    )
    summary_by_query = summarizar_registros(
        records,
        ["profile", "capacity_scenario", "scenario", "query_id", "cache_mode"],
        max_p95_ms,
        max_error_rate,
    )
    errors = [record for record in records if record["status"] != "OK"]
    cache_gain_by_query = calcular_ganho_cache(summary_by_query)

    write_csv(out_dir / "raw_requests.csv", records, RAW_FIELDS)
    write_csv(out_dir / "summary_by_concurrency.csv", summary_by_concurrency, SUMMARY_CONCURRENCY_FIELDS)
    write_csv(out_dir / "summary_by_query.csv", summary_by_query, SUMMARY_QUERY_FIELDS)
    for cache_mode in ("cold", "warm"):
        cache_records = [record for record in records if record.get("cache_mode") == cache_mode]
        cache_summary_concurrency = summarizar_registros(
            cache_records,
            ["profile", "capacity_scenario", "concurrency"],
            max_p95_ms,
            max_error_rate,
        )
        cache_summary_query = summarizar_registros(
            cache_records,
            ["profile", "capacity_scenario", "scenario", "query_id", "cache_mode"],
            max_p95_ms,
            max_error_rate,
        )
        write_csv(out_dir / f"raw_requests_{cache_mode}.csv", cache_records, RAW_FIELDS)
        write_csv(
            out_dir / f"summary_by_concurrency_{cache_mode}.csv",
            cache_summary_concurrency,
            SUMMARY_CONCURRENCY_FIELDS,
        )
        write_csv(
            out_dir / f"summary_by_query_{cache_mode}.csv",
            cache_summary_query,
            SUMMARY_QUERY_FIELDS,
        )
    write_csv(out_dir / "cache_gain_by_query.csv", cache_gain_by_query, CACHE_GAIN_FIELDS)
    write_csv(out_dir / "docker_stats.csv", docker_rows, DOCKER_FIELDS)
    write_csv(out_dir / "druid_segments.csv", druid_segments or [], DRUID_SEGMENT_FIELDS)
    write_csv(out_dir / "errors.csv", errors, RAW_FIELDS)

    config_path = out_dir / "config.json"
    config_path.write_text(json.dumps(config, ensure_ascii=True, indent=2), encoding="utf-8")
    (out_dir / "loadstatus.json").write_text(
        json.dumps(loadstatus or {}, ensure_ascii=True, indent=2),
        encoding="utf-8",
    )
    escrever_readme(out_dir, records, summary_by_concurrency, config, cache_gain_by_query)
    return {
        "summary_by_concurrency": summary_by_concurrency,
        "summary_by_query": summary_by_query,
        "cache_gain_by_query": cache_gain_by_query,
        "errors": errors,
    }
