"""
Extrator da Malha Municipal Brasileira via APIs Oficiais do IBGE (`IbgeMunicipiosExtractor`).

Combina a API de Malhas Geográficas v3 (`GeoJSON` de polígonos) com a API de
Localidades v1 (`id` + `nome`) para produzir `data/bronze/ibge/municipios_br.geojson`
no padrão esperado por `ETLDimMunicipios` (FCIS: função pura de combinação + OO Shell HTTP).
"""
from __future__ import annotations

import datetime
import json
import logging
from pathlib import Path
from typing import Any

import requests

from src.core.config.constants import IBGE_DIR
from src.core.contracts.contracts import ExecutablePipelineStep

logger = logging.getLogger(__name__)

URL_MALHAS_BR = (
    "https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR"
    "?formato=application/vnd.geo+json&intrarregiao=municipio&qualidade=intermediaria"
)
URL_LOCALIDADES_MUNI = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"


def combinar_malha_localidades(
    malha_geojson: dict[str, Any],
    localidades: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Função pura (Functional Core): injeta `id` (7 dígitos) e `name` em cada feição
    da malha GeoJSON do IBGE a partir do catálogo de localidades.
    """
    mapa_nomes = {
        str(item["id"]).strip(): str(item.get("nome", "")).strip()
        for item in localidades
        if item.get("id") is not None
    }

    features_enriquecidas: list[dict[str, Any]] = []
    for feat in malha_geojson.get("features", []):
        props = dict(feat.get("properties") or {})
        codarea = str(props.get("codarea") or props.get("id") or "").strip()
        props["id"] = codarea
        props["name"] = mapa_nomes.get(codarea, props.get("name", ""))
        features_enriquecidas.append(
            {
                "type": "Feature",
                "properties": props,
                "geometry": feat.get("geometry"),
            }
        )

    return {
        "type": "FeatureCollection",
        "features": features_enriquecidas,
    }


class IbgeMunicipiosExtractor(ExecutablePipelineStep[Path]):
    """Extrator OO Shell da malha municipal oficial do IBGE para a camada Bronze."""

    def __init__(
        self,
        output_dir: str | Path = IBGE_DIR,
        url_malhas: str = URL_MALHAS_BR,
        url_localidades: str = URL_LOCALIDADES_MUNI,
        timeout_s: float = 120.0,
        http_client: Any | None = None,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.url_malhas = url_malhas
        self.url_localidades = url_localidades
        self.timeout_s = timeout_s
        self._http_client = http_client or requests

    def _registrar_proveniencia(self, registro: dict[str, Any]) -> None:
        prov_path = self.output_dir / "proveniencia.jsonl"
        with open(prov_path, "a", encoding="utf-8") as fp:
            fp.write(json.dumps(registro, ensure_ascii=False) + "\n")

    def _get_json(self, url: str) -> Any:
        resp = self._http_client.get(url, timeout=self.timeout_s)
        if resp.status_code != 200:
            raise RuntimeError(f"Falha ao consultar API do IBGE ({resp.status_code}): {url}")
        return resp.json()

    def _run(self, *args: Any, **kwargs: Any) -> Path:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        logger.info("Baixando malha municipal e localidades do IBGE...")

        malha = self._get_json(self.url_malhas)
        localidades = self._get_json(self.url_localidades)
        geojson_final = combinar_malha_localidades(malha, localidades)

        destino = self.output_dir / "municipios_br.geojson"
        destino_tmp = self.output_dir / "municipios_br.geojson.tmp"
        destino_tmp.write_text(
            json.dumps(geojson_final, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        destino_tmp.replace(destino)

        total = len(geojson_final.get("features", []))
        self._registrar_proveniencia(
            {
                "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "fonte": "IBGE_API_V3",
                "url_malhas": self.url_malhas,
                "url_localidades": self.url_localidades,
                "arquivo": destino.name,
                "feicoes": total,
            }
        )
        logger.info("Malha IBGE salva com %d municípios em %s.", total, destino)
        return destino
