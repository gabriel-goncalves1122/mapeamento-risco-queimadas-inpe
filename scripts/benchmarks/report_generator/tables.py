"""
Construtor de tabelas analíticas e glossário de métricas de capacidade (`CapacityTableBuilder`).

Calcula speedup relativo ao Baseline, eficiência de QPS por par de CPUs alocadas,
classificação de estabilidade operacional (`ESTAVEL`, `LATENCIA_ALTA`, `SATURADO`),
exporta CSVs e delega a exportação LaTeX para `latex_tables.py`.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd

from scripts.benchmarks.capacity_metadata import (
    SCENARIO_CPU,
    SCENARIO_LABELS,
    SCENARIO_MEMORY_GB,
    scenario_profile_rows,
)
from .latex_tables import export_latex_tables


class CapacityTableBuilder:
    """Enriquece os DataFrames da matriz de capacidade e gera artefatos CSV/LaTeX."""

    METRIC_DEFINITIONS: tuple[dict[str, str], ...] = (
        {
            "metrica": "QPS",
            "definicao": "Consultas finalizadas por segundo dentro do bloco medido.",
            "como_ler": "Maior QPS indica maior vazao, mas so e ganho real se erro e p95 continuarem aceitaveis.",
            "cuidado": "QPS pode parecer bom quando muitas consultas falham rapidamente.",
        },
        {
            "metrica": "p50",
            "definicao": "Mediana da latencia: metade das requisicoes foi mais rapida que esse valor.",
            "como_ler": "Mostra a experiencia tipica de consulta.",
            "cuidado": "Nao revela cauda longa nem saturacao.",
        },
        {
            "metrica": "p95",
            "definicao": "Latencia abaixo da qual 95% das requisicoes ficaram.",
            "como_ler": "E a principal metrica de estabilidade percebida em dashboards.",
            "cuidado": "Deve ser lida junto com taxa de erro.",
        },
        {
            "metrica": "p99",
            "definicao": "Latencia de cauda extrema: 99% das requisicoes ficaram abaixo dela.",
            "como_ler": "Indica o custo dos piores casos ainda bem-sucedidos.",
            "cuidado": "Com poucas amostras, oscila bastante; ainda assim revela risco operacional.",
        },
        {
            "metrica": "Taxa de erro",
            "definicao": "Percentual de requisicoes que terminaram com excecao, timeout ou erro HTTP.",
            "como_ler": "Qualquer valor acima de zero em benchmark pequeno merece investigacao.",
            "cuidado": "Nao compare latencia entre cenarios ignorando erros.",
        },
        {
            "metrica": "Saturacao",
            "definicao": "Classificacao derivada de erro ou estouro dos limites configurados no runner.",
            "como_ler": "Marca quando o cenario deixou de sustentar a carga de forma confiavel.",
            "cuidado": "Uma rodada saturada nao deve ser vendida como ganho de performance.",
        },
        {
            "metrica": "Cold-start",
            "definicao": "Execucao com cache de consulta desabilitado para aproximar leitura fria.",
            "como_ler": "Mostra o custo de buscar e processar dados sem reaproveitamento.",
            "cuidado": "Nao representa exatamente reinicio fisico de containers.",
        },
        {
            "metrica": "Warm-start",
            "definicao": "Execucao com cache habilitado e populado para medir reaproveitamento.",
            "como_ler": "Mostra ganho quando dashboards repetem padroes de consulta.",
            "cuidado": "Cache nao corrige falta de CPU/memoria sob alta concorrencia.",
        },
        {
            "metrica": "CPU Docker",
            "definicao": "Percentual de CPU usado pelo container durante a matriz.",
            "como_ler": "Picos acima de 100% indicam uso de mais de um core logico.",
            "cuidado": "Compare com limites de CPU do perfil, nao com a maquina inteira apenas.",
        },
        {
            "metrica": "Memoria Docker",
            "definicao": "Percentual de memoria usada dentro do limite do container.",
            "como_ler": "Queda percentual pode ocorrer porque o limite aumentou, nao porque a carga diminuiu.",
            "cuidado": "Leia junto com CPU e erros do Historical.",
        },
        {
            "metrica": "Loadstatus",
            "definicao": "Percentual de segmentos carregados e disponiveis no Druid.",
            "como_ler": "100% indica que os dados estavam disponiveis para consulta.",
            "cuidado": "Loadstatus bom nao garante performance; apenas disponibilidade.",
        },
    )

    @staticmethod
    def read_csv(path: str | Path) -> pd.DataFrame:
        target = Path(path)
        return pd.read_csv(target) if target.exists() else pd.DataFrame()

    @staticmethod
    def classify_stability(row: Mapping[str, Any] | pd.Series) -> str:
        """Classifica a estabilidade priorizando falhas HTTP/timeouts sobre latência."""
        saturated = str(row.get("saturado", "")).lower() == "true"
        if float(row.get("requests_erro", 0)) > 0 or saturated:
            return "SATURADO"
        if float(row.get("lat_p95_ms", 0)) >= 8000:
            return "LATENCIA_ALTA"
        return "ESTAVEL"

    @classmethod
    def add_enriched_columns(cls, capacity: pd.DataFrame) -> pd.DataFrame:
        """Adiciona colunas derivadas de speedup, QPS/CPU e classe de estabilidade."""
        if capacity.empty:
            return capacity
        capacity = capacity.copy()
        capacity["scenario_label"] = capacity["scenario"].map(SCENARIO_LABELS)
        capacity["allocated_cpu_per_query_node"] = capacity["scenario"].map(SCENARIO_CPU)
        capacity["allocated_memory_gb_per_query_node"] = capacity["scenario"].map(SCENARIO_MEMORY_GB)
        capacity["qps_per_allocated_cpu_pair"] = capacity["qps"] / (
            capacity["allocated_cpu_per_query_node"] * 2.0
        )
        capacity["stable"] = (capacity["requests_erro"] == 0) & (
            ~capacity["saturado"].astype(str).str.lower().eq("true")
        )
        capacity["stability_class"] = capacity.apply(cls.classify_stability, axis=1)

        baseline = capacity[capacity["scenario"] == "scenario_01_baseline"][
            ["concurrency", "qps", "lat_p95_ms"]
        ].rename(columns={"qps": "baseline_qps", "lat_p95_ms": "baseline_p95_ms"})
        capacity = capacity.merge(baseline, on="concurrency", how="left")
        capacity["speedup_vs_baseline_qps"] = capacity["qps"] / capacity["baseline_qps"]
        capacity["p95_delta_vs_baseline_percent"] = (
            (capacity["lat_p95_ms"] - capacity["baseline_p95_ms"]) / capacity["baseline_p95_ms"]
        ) * 100
        return capacity

    @classmethod
    def build_errors_df(cls, matrix_dir: Path) -> pd.DataFrame:
        error_rows: list[dict[str, Any]] = []
        for scenario_dir in sorted(matrix_dir.glob("scenario_*")):
            errors = cls.read_csv(scenario_dir / "errors.csv")
            if errors.empty:
                continue
            grouped = (
                errors.groupby(["capacity_scenario", "concurrency", "query_id", "cache_mode"])
                .size()
                .reset_index(name="erros")
            )
            error_rows.extend(grouped.to_dict("records"))
        if error_rows:
            return pd.DataFrame(error_rows)
        return pd.DataFrame(columns=["capacity_scenario", "concurrency", "query_id", "cache_mode", "erros"])

    @classmethod
    def build_segments_df(cls, matrix_dir: Path) -> pd.DataFrame:
        rows: list[dict[str, Any]] = []
        for scenario_dir in sorted(matrix_dir.glob("scenario_*")):
            segments = cls.read_csv(scenario_dir / "druid_segments.csv")
            if segments.empty:
                continue
            segments.insert(0, "scenario", scenario_dir.name)
            rows.extend(segments.to_dict("records"))
        return pd.DataFrame(rows)

    @staticmethod
    def build_loadstatus_df(matrix_dir: Path) -> pd.DataFrame:
        rows: list[dict[str, Any]] = []
        for scenario_dir in sorted(matrix_dir.glob("scenario_*")):
            path = scenario_dir / "loadstatus.json"
            if not path.exists():
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            for datasource, status in data.items():
                rows.append(
                    {
                        "scenario": scenario_dir.name,
                        "datasource": datasource,
                        "loadstatus_percent": status,
                    }
                )
        return pd.DataFrame(rows)

    @classmethod
    def make_tables(
        cls,
        report_dir: Path,
        capacity: pd.DataFrame,
        docker_peaks: pd.DataFrame,
        query_hotspots: pd.DataFrame,
        cache_gain: pd.DataFrame,
        query_catalog: Sequence[Mapping[str, Any]],
        matrix_dir: Path,
    ) -> None:
        tables_dir = report_dir / "tables"
        errors_df = cls.build_errors_df(matrix_dir)
        segments_df = cls.build_segments_df(matrix_dir)
        loadstatus_df = cls.build_loadstatus_df(matrix_dir)
        query_catalog_df = pd.DataFrame(query_catalog)
        metrics_df = pd.DataFrame(cls.METRIC_DEFINITIONS)

        capacity.to_csv(tables_dir / "capacity_enriched.csv", index=False)
        pd.DataFrame(scenario_profile_rows()).to_csv(tables_dir / "scenario_profiles.csv", index=False)
        query_catalog_df.to_csv(tables_dir / "query_catalog.csv", index=False)
        metrics_df.to_csv(tables_dir / "metric_definitions.csv", index=False)
        errors_df.to_csv(tables_dir / "errors_summary.csv", index=False)
        segments_df.to_csv(tables_dir / "segments_summary.csv", index=False)
        loadstatus_df.to_csv(tables_dir / "loadstatus_summary.csv", index=False)

        export_latex_tables(
            tables_dir=tables_dir,
            capacity=capacity,
            docker_peaks=docker_peaks,
            query_hotspots=query_hotspots,
            cache_gain=cache_gain,
            query_catalog_df=query_catalog_df,
            metrics_df=metrics_df,
            errors_df=errors_df,
            segments_df=segments_df,
            loadstatus_df=loadstatus_df,
        )


METRIC_DEFINITIONS = CapacityTableBuilder.METRIC_DEFINITIONS
read_csv = CapacityTableBuilder.read_csv
classify_stability = CapacityTableBuilder.classify_stability
add_enriched_columns = CapacityTableBuilder.add_enriched_columns
build_errors_df = CapacityTableBuilder.build_errors_df
build_segments_df = CapacityTableBuilder.build_segments_df
build_loadstatus_df = CapacityTableBuilder.build_loadstatus_df
make_tables = CapacityTableBuilder.make_tables
