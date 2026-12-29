"""
Orquestrador de geração de relatórios científicos da matriz de capacidade (`CapacityReportGenerator`).

Coordena `QueryCatalogParser`, `CapacityTableBuilder`, `make_figures` e as funções
de escrita de seções LaTeX em `sections.py` sobre o contrato `ExecutablePipelineStep` (SRP / DIP).
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

from scripts.benchmarks.capacity_metadata import (
    DEFAULT_DOCS_ROOT,
    DEFAULT_MATRIX_DIR,
    DEFAULT_SQL_DIR,
)
from src.core.contracts.contracts import ExecutablePipelineStep

from .figures import make_figures
from .metadata_parser import QueryCatalogParser
from .sections import (
    capacity_row,
    write_main_report,
    write_metrics_guide,
    write_operational_appendix,
    write_query_catalog_report,
    write_readme,
)
from .tables import CapacityTableBuilder


class CapacityReportGenerator(ExecutablePipelineStep[Path]):
    """Gera tabelas CSV/LaTeX, gráficos Matplotlib e relatórios `.tex` da matriz Druid."""

    REPORT_NAMES: tuple[str, ...] = (
        "relatorio_capacidade_druid",
        "guia_metricas_benchmark",
        "catalogo_queries_benchmark",
        "apendice_evidencias_operacionais",
    )
    STALE_REPORT_NAMES: tuple[str, ...] = (
        "apendice_queries_benchmark",
        "apendice_metricas_operacionais",
    )
    STALE_TABLE_FILES: tuple[str, ...] = (
        "cache_gain.tex",
        "capacity_summary.tex",
        "docker_peaks.tex",
        "errors_summary.tex",
        "query_catalog.tex",
        "query_hotspots.tex",
    )

    def __init__(
        self,
        matrix_dir: str | Path = DEFAULT_MATRIX_DIR,
        output_dir: str | Path | None = None,
        sql_dir: str | Path = DEFAULT_SQL_DIR,
    ) -> None:
        self.matrix_dir = Path(matrix_dir).resolve()
        self.output_dir = Path(output_dir).resolve() if output_dir else DEFAULT_DOCS_ROOT / self.matrix_dir.name
        self.sql_dir = Path(sql_dir)

    @staticmethod
    def ensure_dirs(report_dir: Path) -> None:
        for name in ("tex", "figures", "tables", "pdf"):
            (report_dir / name).mkdir(parents=True, exist_ok=True)

    @classmethod
    def clean_stale_reports(cls, report_dir: Path) -> None:
        for report in cls.STALE_REPORT_NAMES:
            for folder in ("tex", "pdf"):
                for suffix in (".tex", ".pdf", ".aux", ".log", ".out", ".compile.log"):
                    path = report_dir / folder / f"{report}{suffix}"
                    if path.exists():
                        path.unlink()
        for table_file in cls.STALE_TABLE_FILES:
            path = report_dir / "tables" / table_file
            if path.exists():
                path.unlink()

    @staticmethod
    def hardware_snapshot() -> dict[str, Any]:
        cpu_count = os.cpu_count() or 0
        mem_total_gib: Any = ""
        mem_available_gib: Any = ""
        meminfo = Path("/proc/meminfo")
        if meminfo.exists():
            info = {}
            for line in meminfo.read_text(encoding="utf-8").splitlines():
                key, raw = line.split(":", 1)
                info[key] = float(raw.strip().split()[0])
            mem_total_gib = round(info.get("MemTotal", 0) / 1024 / 1024, 2)
            mem_available_gib = round(info.get("MemAvailable", 0) / 1024 / 1024, 2)
        return {
            "cpu_count": cpu_count,
            "mem_total_gib": mem_total_gib,
            "mem_available_gib": mem_available_gib,
        }

    capacity_row = staticmethod(capacity_row)
    write_main_report = staticmethod(write_main_report)
    write_metrics_guide = staticmethod(write_metrics_guide)
    write_query_catalog_report = staticmethod(write_query_catalog_report)
    write_operational_appendix = staticmethod(write_operational_appendix)
    write_readme = staticmethod(write_readme)

    def _run(self) -> Path:
        self.ensure_dirs(self.output_dir)
        self.clean_stale_reports(self.output_dir)

        capacity = CapacityTableBuilder.read_csv(self.matrix_dir / "capacity_comparison.csv")
        docker_peaks = CapacityTableBuilder.read_csv(self.matrix_dir / "docker_peaks.csv")
        query_hotspots = CapacityTableBuilder.read_csv(self.matrix_dir / "query_hotspots.csv")
        cache_gain = CapacityTableBuilder.read_csv(self.matrix_dir / "cache_gain_by_query.csv")

        capacity = CapacityTableBuilder.add_enriched_columns(capacity)
        query_catalog = QueryCatalogParser.read_query_catalog(self.sql_dir)

        make_figures(self.output_dir, capacity, docker_peaks, cache_gain, query_hotspots)
        CapacityTableBuilder.make_tables(
            self.output_dir,
            capacity,
            docker_peaks,
            query_hotspots,
            cache_gain,
            query_catalog,
            self.matrix_dir,
        )
        self.write_main_report(self.output_dir, capacity, self.matrix_dir, self.hardware_snapshot())
        self.write_metrics_guide(self.output_dir)
        self.write_query_catalog_report(self.output_dir, query_catalog)
        self.write_operational_appendix(self.output_dir)
        self.write_readme(self.output_dir, self.matrix_dir)
        return self.output_dir


REPORT_NAMES = CapacityReportGenerator.REPORT_NAMES
STALE_REPORT_NAMES = CapacityReportGenerator.STALE_REPORT_NAMES
STALE_TABLE_FILES = CapacityReportGenerator.STALE_TABLE_FILES
ensure_dirs = CapacityReportGenerator.ensure_dirs
clean_stale_reports = CapacityReportGenerator.clean_stale_reports
hardware_snapshot = CapacityReportGenerator.hardware_snapshot


def generate(
    matrix_dir: str | Path,
    output_dir: str | Path | None = None,
    sql_dir: str | Path = DEFAULT_SQL_DIR,
) -> Path:
    """Função fachada para geração dos artefatos de relatório de capacidade."""
    return CapacityReportGenerator(matrix_dir=matrix_dir, output_dir=output_dir, sql_dir=sql_dir).execute()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Gera relatorios cientificos da matriz Druid.")
    parser.add_argument("--matrix-dir", type=Path, default=DEFAULT_MATRIX_DIR)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--sql-dir", type=Path, default=DEFAULT_SQL_DIR)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report_dir = generate(args.matrix_dir, args.output_dir, args.sql_dir)
    print(f"Relatorios gerados em {report_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
