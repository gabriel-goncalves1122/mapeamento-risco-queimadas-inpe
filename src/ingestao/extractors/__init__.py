"""Extratores da Camada Bronze do ecossistema CCO DataOps."""
from src.ingestao.extractors.ingestion_aneel import AneelArcGisExtractor
from src.ingestao.extractors.ingestion_inpe import InpeQueimadasExtractor

__all__ = [
    "AneelArcGisExtractor",
    "InpeQueimadasExtractor",
]
