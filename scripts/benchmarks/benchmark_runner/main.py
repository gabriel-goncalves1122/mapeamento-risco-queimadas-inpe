"""CLI e orquestração do runner de benchmark de carga contra o Druid SQL."""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from .config import (
    CACHE_GAIN_FIELDS,
    DEFAULT_BROKER_URL,
    DEFAULT_CONTAINERS,
    DEFAULT_COORDINATOR_URL,
    DEFAULT_OUT_ROOT,
    DEFAULT_SQL_DIR,
    DOCKER_FIELDS,
    DRUID_SEGMENT_FIELDS,
    FORBIDDEN_COMMANDS,
    FORBIDDEN_REFERENCES,
    PROFILE_CONFIGS,
    RAW_FIELDS,
    SUMMARY_CONCURRENCY_FIELDS,
    SUMMARY_QUERY_FIELDS,
)
from .docker_sampler import DockerSampler, coletar_docker_stats
from .executor import (
    build_work_items,
    carregar_queries,
    coletar_druid_segments,
    executar_items,
    executar_items_capacity,
    fetch_json,
    healthcheck,
)
from .stats import calcular_ganho_cache, primeiro_ponto_saturacao, summarizar_registros
from .storage import escrever_readme, resolver_out_dir, salvar_resultados, write_csv


def parse_int_list(texto):
    valores = []
    for parte in texto.split(","):
        parte = parte.strip()
        if parte:
            valores.append(int(parte))
    if not valores:
        raise ValueError("Lista de concorrencia vazia.")
    return valores


def cache_modes_from_arg(valor, default_modes):
    if valor is None:
        return list(default_modes)
    if valor == "both":
        return ["cold", "warm"]
    return [valor]


def parse_args():
    parser = argparse.ArgumentParser(description="Executa benchmark de carga contra o Druid SQL.")
    parser.add_argument("--profile", choices=sorted(PROFILE_CONFIGS), default="smoke")
    parser.add_argument("--broker-url", default=DEFAULT_BROKER_URL)
    parser.add_argument("--coordinator-url", default=DEFAULT_COORDINATOR_URL)
    parser.add_argument("--sql-dir", type=Path, default=DEFAULT_SQL_DIR)
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    parser.add_argument("--run-id")
    parser.add_argument("--capacity-scenario", default=os.getenv("DRUID_CAPACITY_SCENARIO", "manual"))
    parser.add_argument("--concurrency", help="Lista separada por virgula. Ex: 1,2,4")
    parser.add_argument("--rounds", type=int)
    parser.add_argument("--cache-mode", choices=("cold", "warm", "both"))
    parser.add_argument("--duration-seconds", type=int)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--collect-docker", action="store_true")
    parser.add_argument("--docker-interval", type=float, default=2.0)
    parser.add_argument("--containers", default=",".join(DEFAULT_CONTAINERS))
    parser.add_argument("--max-p95-ms", type=float)
    parser.add_argument("--max-error-rate", type=float)
    parser.add_argument("--no-stop-on-saturation", action="store_true")
    parser.add_argument("--fail-on-query-error", action="store_true")
    parser.add_argument("--confirm-breaker", action="store_true")
    return parser.parse_args()


def main():
    args = parse_args()
    profile_config = dict(PROFILE_CONFIGS[args.profile])
    if args.profile == "breaker" and not args.confirm_breaker:
        print("O perfil breaker exige --confirm-breaker.", file=sys.stderr)
        return 2

    concurrency_levels = (
        parse_int_list(args.concurrency)
        if args.concurrency
        else list(profile_config["concurrency_levels"])
    )
    rounds = args.rounds if args.rounds is not None else int(profile_config["rounds"])
    cache_modes = cache_modes_from_arg(args.cache_mode, profile_config["cache_modes"])
    duration_seconds = (
        args.duration_seconds
        if args.duration_seconds is not None
        else int(profile_config["duration_seconds"])
    )
    max_p95_ms = args.max_p95_ms if args.max_p95_ms is not None else float(profile_config["max_p95_ms"])
    max_error_rate = (
        args.max_error_rate if args.max_error_rate is not None else float(profile_config["max_error_rate"])
    )
    stop_on_saturation = bool(profile_config["stop_on_saturation"]) and not args.no_stop_on_saturation
    containers = [item.strip() for item in args.containers.split(",") if item.strip()]

    queries = carregar_queries(args.sql_dir)
    if not queries:
        print(f"Nenhum SQL encontrado em {args.sql_dir}.", file=sys.stderr)
        return 1

    try:
        healthcheck(args.broker_url, args.timeout)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    out_dir = resolver_out_dir(args.out_root, args.run_id)
    config = {
        "profile": args.profile,
        "capacity_scenario": args.capacity_scenario,
        "broker_url": args.broker_url,
        "coordinator_url": args.coordinator_url,
        "sql_dir": str(args.sql_dir),
        "out_dir": str(out_dir),
        "concurrency_levels": concurrency_levels,
        "rounds": rounds,
        "cache_modes": cache_modes,
        "duration_seconds": duration_seconds,
        "timeout": args.timeout,
        "seed": args.seed,
        "collect_docker": args.collect_docker,
        "docker_interval": args.docker_interval,
        "containers": containers,
        "max_p95_ms": max_p95_ms,
        "max_error_rate": max_error_rate,
        "stop_on_saturation": stop_on_saturation,
        "fail_on_query_error": args.fail_on_query_error,
        "queries": [query.query_id for query in queries],
    }
    druid_segments = coletar_druid_segments(args.broker_url, args.timeout)
    try:
        loadstatus = fetch_json(f"{args.coordinator_url.rstrip('/')}/druid/coordinator/v1/loadstatus", args.timeout)
    except Exception as exc:
        loadstatus = {"erro": str(exc)}

    sampler = DockerSampler(args.collect_docker, args.docker_interval, containers)
    records = []
    sampler.start()
    try:
        for concurrency in concurrency_levels:
            sampler.set_concurrency(concurrency)
            print(f"Executando profile={args.profile} concurrency={concurrency}")
            if duration_seconds > 0:
                deadline = time.perf_counter() + duration_seconds
                round_offset = 0
                level_records = []
                while time.perf_counter() < deadline:
                    items = build_work_items(
                        queries, 1, cache_modes, args.seed, concurrency, round_offset=round_offset
                    )
                    level_records.extend(
                        executar_items_capacity(
                            items, args.profile, args.capacity_scenario, concurrency, args.broker_url, args.timeout
                        )
                    )
                    round_offset += 1
            else:
                items = build_work_items(queries, rounds, cache_modes, args.seed, concurrency)
                level_records = executar_items_capacity(
                    items, args.profile, args.capacity_scenario, concurrency, args.broker_url, args.timeout
                )

            records.extend(level_records)
            level_summary = summarizar_registros(
                level_records, ["profile", "capacity_scenario", "concurrency"], max_p95_ms, max_error_rate
            )
            if level_summary:
                resumo = level_summary[0]
                print(
                    "  requests={requests_total} p95={lat_p95_ms}ms "
                    "qps={qps} errors={requests_erro} saturated={saturado}".format(**resumo)
                )
                if stop_on_saturation and resumo["saturado"]:
                    print("  Saturacao detectada; interrompendo rampa por seguranca.")
                    break
    finally:
        sampler.stop()

    resultado = salvar_resultados(
        out_dir,
        records,
        sampler.rows,
        config,
        max_p95_ms,
        max_error_rate,
        druid_segments=druid_segments,
        loadstatus=loadstatus,
    )
    print(f"Resultados salvos em {out_dir}")
    return 3 if args.fail_on_query_error and resultado["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
