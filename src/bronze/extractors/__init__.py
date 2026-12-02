"""Extratores da Camada Bronze do ecossistema CCO DataOps."""
from src.bronze.extractors.ingestion_aneel import AneelArcGisExtractor
from src.bronze.extractors.ingestion_inpe import InpeQueimadasExtractor

__all__ = [
    "AneelArcGisExtractor",
    "InpeQueimadasExtractor",
]
