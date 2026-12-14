"""
Configuração centralizada de logging para todas as camadas (Bronze, Prata e Ouro).

Fornece formato enxuto, legível e indicativo para engenheiros de dados, com
suporte opcional a gravação em arquivo UTF-8 para auditoria.
"""
from __future__ import annotations

import logging
from pathlib import Path


def configurar_logging(
    nivel: int = logging.INFO,
    arquivo_log: str | Path | None = None,
) -> None:
    """Inicializa handlers padrão de console (e arquivo opcional) sem duplicar handlers."""
    formato = "%(asctime)s | %(levelname)-5s | %(name)s | %(message)s"
    handlers: list[logging.Handler] = [logging.StreamHandler()]

    if arquivo_log is not None:
        caminho = Path(arquivo_log)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(caminho, encoding="utf-8"))

    logging.basicConfig(
        level=nivel,
        format=formato,
        datefmt="%H:%M:%S",
        handlers=handlers,
        force=True,
    )
