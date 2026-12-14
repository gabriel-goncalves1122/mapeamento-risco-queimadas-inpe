"""
Ponto de entrada CLI para registro de Lookups URI no Apache Druid (`04_druid_lookups.py`).

Ponto de entrada em `scripts/run/` para automações e esteiras CI/CD.
A implementação de domínio reside em `src.processamento.lookups.registrador_druid`.
"""
from __future__ import annotations

import logging
import sys

from src.processamento.lookups.registrador_druid import DruidLookupRegistrar


def main() -> int:
    """Entrypoint CLI de registro dos lookups no Druid."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
    ok = DruidLookupRegistrar().execute()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
