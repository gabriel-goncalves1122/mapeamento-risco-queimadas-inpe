"""Exportação das tabelas LaTeX (`.tex`) derivadas da matriz de capacidade Druid."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from scripts.benchmarks.capacity_metadata import scenario_profile_rows
from .latex_writer import LatexReportWriter


def export_latex_tables(
    tables_dir: Path,
    capacity: pd.DataFrame,
    docker_peaks: pd.DataFrame,
    query_hotspots: pd.DataFrame,
    cache_gain: pd.DataFrame,
    query_catalog_df: pd.DataFrame,
    metrics_df: pd.DataFrame,
    errors_df: pd.DataFrame,
    segments_df: pd.DataFrame,
    loadstatus_df: pd.DataFrame,
) -> None:
    """Grava todos os arquivos `.tex` de tabelas do relatório e do apêndice."""
    LatexReportWriter.to_latex_table(
        tables_dir / "scenario_profiles.tex",
        pd.DataFrame(scenario_profile_rows()),
        ["label", "cpu", "memory_gb", "threads", "merge_buffers", "tradeoff"],
        ["Cenario", "CPU", "GB", "Threads", "Merge", "Trade-off"],
        "Perfis de capacidade aplicados ao Broker e ao Historical.",
        widths=[
            r"p{0.12\textwidth}", r"p{0.08\textwidth}", r"p{0.08\textwidth}",
            r"p{0.10\textwidth}", r"p{0.10\textwidth}", r"p{0.42\textwidth}",
        ],
    )
    LatexReportWriter.to_latex_table(
        tables_dir / "capacity_main_summary.tex",
        capacity[["scenario_label", "concurrency", "qps", "lat_p95_ms", "requests_erro", "stability_class"]],
        ["scenario_label", "concurrency", "qps", "lat_p95_ms", "requests_erro", "stability_class"],
        ["Cenario", "Conc.", "QPS", "p95 ms", "Erros", "Classe"],
        "Resumo compacto para leitura no relatorio principal.",
        widths=[
            r"p{0.28\textwidth}", r"p{0.09\textwidth}", r"p{0.11\textwidth}",
            r"p{0.13\textwidth}", r"p{0.10\textwidth}", r"p{0.16\textwidth}",
        ],
    )
    LatexReportWriter.to_latex_table(
        tables_dir / "metric_definitions.tex",
        metrics_df,
        ["metrica", "definicao", "como_ler", "cuidado"],
        ["Metrica", "Definicao", "Como ler", "Cuidado"],
        "Glossario de metricas usadas na matriz.",
        widths=[r"p{0.14\textwidth}", r"p{0.28\textwidth}", r"p{0.28\textwidth}", r"p{0.22\textwidth}"],
        font_size=r"\footnotesize",
    )
    full_cols = [
        "scenario_label", "concurrency", "requests_total", "requests_erro",
        "error_rate_percent", "qps", "lat_avg_ms", "lat_p50_ms",
        "lat_p90_ms", "lat_p95_ms", "lat_p99_ms", "lat_max_ms", "stability_class",
    ]
    LatexReportWriter.to_latex_table(
        tables_dir / "capacity_full_landscape.tex",
        capacity[full_cols],
        full_cols,
        ["Cenario", "Conc.", "Req.", "Erros", "Erro %", "QPS", "Avg", "p50", "p90", "p95", "p99", "Max", "Classe"],
        "Tabela completa de capacidade por cenario e concorrencia.",
        widths=[
            r"p{0.19\linewidth}", r"p{0.05\linewidth}", r"p{0.05\linewidth}", r"p{0.05\linewidth}",
            r"p{0.06\linewidth}", r"p{0.06\linewidth}", r"p{0.06\linewidth}", r"p{0.06\linewidth}",
            r"p{0.06\linewidth}", r"p{0.06\linewidth}", r"p{0.06\linewidth}", r"p{0.06\linewidth}",
            r"p{0.09\linewidth}",
        ],
        font_size=r"\scriptsize",
        landscape=True,
    )
    LatexReportWriter.to_latex_table(
        tables_dir / "docker_peaks_full.tex",
        docker_peaks,
        ["scenario", "container", "samples", "cpu_avg_percent", "cpu_max_percent", "mem_avg_percent", "mem_max_percent"],
        ["Cenario", "Container", "Amostras", "CPU media %", "CPU max %", "Mem media %", "Mem max %"],
        "Picos e medias observadas nos containers durante a matriz.",
        widths=[
            r"p{0.20\textwidth}", r"p{0.17\textwidth}", r"p{0.10\textwidth}",
            r"p{0.12\textwidth}", r"p{0.12\textwidth}", r"p{0.12\textwidth}", r"p{0.12\textwidth}",
        ],
        font_size=r"\footnotesize",
    )
    LatexReportWriter.to_latex_table(
        tables_dir / "query_hotspots_full.tex",
        query_hotspots.head(30),
        ["scenario", "query_id", "cache_mode", "lat_p95_ms", "lat_p99_ms", "requests_erro", "error_rate_percent"],
        ["Cenario", "Query", "Cache", "p95 ms", "p99 ms", "Erros", "Erro %"],
        "Maiores hotspots de latencia p95.",
        widths=[
            r"p{0.19\textwidth}", r"p{0.36\textwidth}", r"p{0.08\textwidth}",
            r"p{0.09\textwidth}", r"p{0.09\textwidth}", r"p{0.07\textwidth}", r"p{0.08\textwidth}",
        ],
        font_size=r"\scriptsize",
    )
    LatexReportWriter.to_latex_table(
        tables_dir / "cache_gain_full.tex",
        cache_gain.head(30),
        [
            "capacity_scenario_dir", "query_id", "p95_gain_percent",
            "cold_p95_ms", "warm_p95_ms", "cold_error_rate_percent", "warm_error_rate_percent",
        ],
        ["Cenario", "Query", "Ganho p95 %", "Cold p95", "Warm p95", "Erro cold %", "Erro warm %"],
        "Maiores ganhos de warm-start por p95.",
        widths=[
            r"p{0.19\textwidth}", r"p{0.35\textwidth}", r"p{0.10\textwidth}",
            r"p{0.09\textwidth}", r"p{0.09\textwidth}", r"p{0.09\textwidth}", r"p{0.09\textwidth}",
        ],
        font_size=r"\scriptsize",
    )
    LatexReportWriter.to_latex_table(
        tables_dir / "errors_full.tex",
        errors_df.head(50),
        ["capacity_scenario", "concurrency", "query_id", "cache_mode", "erros"],
        ["Cenario", "Conc.", "Query", "Cache", "Erros"],
        "Resumo dos erros observados nos cenarios saturados.",
        widths=[
            r"p{0.22\textwidth}", r"p{0.08\textwidth}", r"p{0.42\textwidth}",
            r"p{0.10\textwidth}", r"p{0.08\textwidth}",
        ],
        font_size=r"\footnotesize",
    )
    LatexReportWriter.to_latex_table(
        tables_dir / "query_catalog_summary.tex",
        query_catalog_df[["query_id", "familia", "padrao_carga", "datasource", "objetivo"]],
        ["query_id", "familia", "padrao_carga", "datasource", "objetivo"],
        ["Query", "Familia", "Padrao", "Datasource", "Objetivo"],
        "Catalogo resumido das queries executadas.",
        widths=[
            r"p{0.27\textwidth}", r"p{0.16\textwidth}", r"p{0.14\textwidth}",
            r"p{0.21\textwidth}", r"p{0.20\textwidth}",
        ],
        font_size=r"\scriptsize",
        landscape=True,
    )
    if not segments_df.empty:
        LatexReportWriter.to_latex_table(
            tables_dir / "segments_summary.tex",
            segments_df.head(60),
            list(segments_df.columns),
            list(segments_df.columns),
            "Segmentos Druid observados por cenario.",
            font_size=r"\scriptsize",
            landscape=True,
        )
    if not loadstatus_df.empty:
        LatexReportWriter.to_latex_table(
            tables_dir / "loadstatus_summary.tex",
            loadstatus_df,
            ["scenario", "datasource", "loadstatus_percent"],
            ["Cenario", "Datasource", "Loadstatus %"],
            "Loadstatus por datasource e cenario.",
            widths=[r"p{0.28\textwidth}", r"p{0.45\textwidth}", r"p{0.16\textwidth}"],
        )
