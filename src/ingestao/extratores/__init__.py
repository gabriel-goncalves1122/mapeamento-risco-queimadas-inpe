"""Extratores da Camada Bronze do ecossistema CCO DataOps."""
from src.ingestao.extratores.extrator_aneel import AneelArcGisExtractor
from src.ingestao.extratores.extrator_cnes import CnesHospitaisExtractor
from src.ingestao.extratores.extrator_dnit import DnitRodoviasExtractor
from src.ingestao.extratores.extrator_funai import FunaiTerrasIndigenasExtractor
from src.ingestao.extratores.extrator_ibge import IbgeMunicipiosExtractor
from src.ingestao.extratores.extrator_inpe import InpeQueimadasExtractor

__all__ = [
    "AneelArcGisExtractor",
    "CnesHospitaisExtractor",
    "DnitRodoviasExtractor",
    "FunaiTerrasIndigenasExtractor",
    "IbgeMunicipiosExtractor",
    "InpeQueimadasExtractor",
]
