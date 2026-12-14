#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$PROJECT_ROOT"

echo "=================================================="
echo "🌐 Etapa 0: Ingestão Bronze (APIs Oficiais)"
echo "=================================================="

uv run python -c "
from src.core.config.logging_config import configurar_logging
configurar_logging()
from src.ingestao.extratores import (
    InpeQueimadasExtractor,
    IbgeMunicipiosExtractor,
    FunaiTerrasIndigenasExtractor,
    DnitRodoviasExtractor,
    CnesHospitaisExtractor,
    AneelArcGisExtractor,
)
InpeQueimadasExtractor(modo='periodo', data_ref='202401').execute()
for cls in (
    IbgeMunicipiosExtractor,
    FunaiTerrasIndigenasExtractor,
    DnitRodoviasExtractor,
    CnesHospitaisExtractor,
    AneelArcGisExtractor,
):
    cls().execute()
"

echo
echo "✅ Etapa 0 concluída: Camada Bronze populada."
