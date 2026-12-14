"""
Orquestrador orientado a objetos das dimensões espaciais (`DimensionETLOrchestrator`).

Substitui o disparo acoplado de subprocessos por composição polimórfica sobre
contratos `ExecutablePipelineStep` e `DataValidatorBase` (OCP / DIP).
"""
from __future__ import annotations

import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Sequence

from src.core.config.logging_config import configurar_logging
from src.core.contracts.contracts import DataValidatorBase, ExecutablePipelineStep, ValidationReport
from src.ingestao.extratores.extrator_aneel import AneelArcGisExtractor
from src.processamento.etl.dim_hospitais import ETLDimHospitais
from src.processamento.etl.dim_municipios import ETLDimMunicipios
from src.processamento.etl.dim_linhas_transmissao import ETLDimLinhasTransmissao
from src.processamento.etl.dim_sistemas_isolados import ETLDimSistemasIsolados
from src.processamento.etl.dim_subestacoes import ETLDimSubestacoes
from src.processamento.etl.dim_rodovias_federais import ETLDimRodoviasFederais
from src.processamento.etl.dim_terras_indigenas import ETLDimTerrasIndigenas
from src.processamento.validadores.integridade_dimensoes import DimensionIntegrityValidator
from src.processamento.validadores.joins_hospital_municipio import HospitalMunicipioJoinValidator

CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = Path(__file__).resolve().parents[3]
BRONZE_SRC = PROJECT_ROOT / "src" / "ingestao" / "extractors"
VALIDATORS_DIR = CURRENT_DIR.parent / "validators"

logger = logging.getLogger(__name__)

# Mantido para retrocompatibilidade com scripts externos que inspecionam a ordem batch
SCRIPTS_PIPELINE = [
    ("dim_municipios.py", CURRENT_DIR / "dim_municipios.py"),
    ("dim_hospitais.py", CURRENT_DIR / "dim_hospitais.py"),
    ("dim_terras_indigenas.py", CURRENT_DIR / "dim_terras_indigenas.py"),
    ("dim_rodovias_federais.py", CURRENT_DIR / "dim_rodovias_federais.py"),
    ("ingestion_aneel.py", BRONZE_SRC / "ingestion_aneel.py"),
    ("dim_linhas_transmissao.py", CURRENT_DIR / "dim_linhas_transmissao.py"),
    ("dim_subestacoes.py", CURRENT_DIR / "dim_subestacoes.py"),
    ("dim_sistemas_isolados.py", CURRENT_DIR / "dim_sistemas_isolados.py"),
]

SCRIPTS_VALIDACAO = [
    ("hospital_municipality_joins.py", VALIDATORS_DIR / "hospital_municipality_joins.py"),
]


class DimensionETLOrchestrator(ExecutablePipelineStep):
    """
    Controlador de execução das dimensões da camada Silver.

    Executa sequencialmente cada classe de dimensão em memória, cronometrando
    a latência individual e consolidando os relatórios de qualidade dos validadores.
    """

    def __init__(
        self,
        steps: Sequence[ExecutablePipelineStep] | None = None,
        validators: Sequence[DataValidatorBase] | None = None,
    ) -> None:
        self.steps = list(steps) if steps is not None else [
            ETLDimMunicipios(),
            ETLDimHospitais(),
            ETLDimTerrasIndigenas(),
            ETLDimRodoviasFederais(),
            AneelArcGisExtractor(),
            ETLDimLinhasTransmissao(),
            ETLDimSubestacoes(),
            ETLDimSistemasIsolados(),
        ]
        self.validators = list(validators) if validators is not None else [
            HospitalMunicipioJoinValidator(),
            DimensionIntegrityValidator(),
        ]

    def _executar_etapa(self, step: ExecutablePipelineStep) -> Any:
        logger.info("--- [POO] Executando componente: %s ---", step.step_name)
        return step.execute()

    def _executar_validador(self, validator: DataValidatorBase) -> ValidationReport:
        logger.info("--- [QA] Executando validador: %s ---", validator.step_name)
        relatorio = validator.execute()
        status_icone = "PASSOU" if relatorio.is_valid else "FALHOU"
        logger.info(
            "   [%s] Cobertura: %.1f%% (%s/%s registros)",
            status_icone,
            relatorio.coverage_pct,
            relatorio.matched_records,
            relatorio.total_records,
        )
        return relatorio

    def _run(self, *args: Any, **kwargs: Any) -> list[ValidationReport]:
        logger.info("INICIANDO ORQUESTRACAO DO DATA LAKEHOUSE (ETL BATCH)")
        logger.info("Diretório base: %s", CURRENT_DIR)
        inicio_total = time.perf_counter()

        resultados_etapas: dict[str, Any] = {}
        for step in self.steps:
            resultados_etapas[step.step_name] = self._executar_etapa(step)

        logger.info("INICIANDO AUDITORIA E TESTES DE CONTRATO (QA)")
        relatorios_validacao: list[ValidationReport] = []
        for val in self.validators:
            relatorios_validacao.append(self._executar_validador(val))

        tempo_total_s = time.perf_counter() - inicio_total
        logger.info("ETL e Auditoria concluídos com sucesso em %.2f segundos!", tempo_total_s)

        return relatorios_validacao


def rodar_script(nome_script: str, caminho_completo: Path) -> None:
    """Fallback procedural para compatibilidade retroativa."""
    logger.info("--- Executando: %s ---", nome_script)
    if not caminho_completo.exists():
        logger.error("Arquivo não encontrado: %s", caminho_completo)
        sys.exit(1)

    resultado = subprocess.run([sys.executable, str(caminho_completo)], capture_output=False)
    if resultado.returncode != 0:
        logger.error("[ERRO CRÍTICO] Falha ao executar %s.", nome_script)
        sys.exit(resultado.returncode)


def orquestrar_etl() -> list[ValidationReport]:
    """Ponto de entrada canônico da camada Silver."""
    return DimensionETLOrchestrator().execute()


if __name__ == "__main__":
    configurar_logging()
    orquestrar_etl()
