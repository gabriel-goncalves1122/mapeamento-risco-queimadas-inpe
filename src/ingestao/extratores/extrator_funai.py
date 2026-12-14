"""
Extrator de Terras Indígenas via GeoServer WFS da FUNAI (`FunaiTerrasIndigenasExtractor`).

Consulta a camada oficial `CMR-PUBLICO:lim_terra_indigena_a` em GeoJSON e gera
`mapa_terras_indigenas.geojson` + `tis_poligonais.csv` em `data/bronze/funai/`,
alinhados ao contrato de entrada de `ETLDimTerrasIndigenas` (FCIS).
"""
from __future__ import annotations

import datetime
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from src.core.config.constants import FUNAI_DIR
from src.core.contracts.contracts import ExecutablePipelineStep

logger = logging.getLogger(__name__)

URL_FUNAI_WFS = "https://cmr.funai.gov.br/geoserver/wfs"
CAMADA_FUNAI_TI = "CMR-PUBLICO:lim_terra_indigena_a"


def transformar_wfs_funai(
    geojson_wfs: dict[str, Any],
) -> tuple[dict[str, Any], pd.DataFrame]:
    """
    Função pura (Functional Core): normaliza o GeoJSON WFS da FUNAI para gerar
    o GeoJSON (`codigo_ti`) e o DataFrame tabular (`tis_poligonais.csv`).
    """
    features_out: list[dict[str, Any]] = []
    linhas_csv: list[dict[str, Any]] = []

    for feat in geojson_wfs.get("features", []):
        props = dict(feat.get("properties") or {})
        codigo = str(props.get("co_funai") or props.get("codigo_ti") or "").strip()
        if not codigo:
            continue

        props_geo = dict(props)
        props_geo["codigo_ti"] = codigo
        features_out.append(
            {
                "type": "Feature",
                "properties": props_geo,
                "geometry": feat.get("geometry"),
            }
        )

        linhas_csv.append(
            {
                "terrai_codigo": codigo,
                "terrai_nome": props.get("no_ti", ""),
                "etnia_nome": props.get("no_grupo_etnico", ""),
                "municipio_nome": props.get("no_municipio", ""),
                "uf_sigla": props.get("sg_uf", ""),
                "superficie_perimetro_ha": props.get("nu_area_ha", 0.0),
                "fase_ti": props.get("ds_fase_ti", ""),
                "modalidade_ti": props.get("ds_modalidade", ""),
                "cr": props.get("ds_cr", ""),
                "faixa_fronteira": props.get("st_faixa_fronteira", ""),
            }
        )

    geojson_out = {"type": "FeatureCollection", "features": features_out}
    df_out = pd.DataFrame(linhas_csv)
    return geojson_out, df_out


class FunaiTerrasIndigenasExtractor(ExecutablePipelineStep[dict[str, Path]]):
    """Extrator OO Shell de Terras Indígenas via WFS oficial da FUNAI."""

    def __init__(
        self,
        output_dir: str | Path = FUNAI_DIR,
        url_wfs: str = URL_FUNAI_WFS,
        type_name: str = CAMADA_FUNAI_TI,
        timeout_s: float = 120.0,
        http_client: Any | None = None,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.url_wfs = url_wfs
        self.type_name = type_name
        self.timeout_s = timeout_s
        self._http_client = http_client or requests

    def _registrar_proveniencia(self, registro: dict[str, Any]) -> None:
        prov_path = self.output_dir / "proveniencia.jsonl"
        with open(prov_path, "a", encoding="utf-8") as fp:
            fp.write(json.dumps(registro, ensure_ascii=False) + "\n")

    def _run(self, *args: Any, **kwargs: Any) -> dict[str, Path]:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        params = {
            "service": "WFS",
            "version": "1.1.0",
            "request": "GetFeature",
            "typeName": self.type_name,
            "outputFormat": "application/json",
            "srsName": "EPSG:4326",
        }

        logger.info("Consultando WFS FUNAI (%s)...", self.type_name)
        resp = self._http_client.get(self.url_wfs, params=params, timeout=self.timeout_s)
        if resp.status_code != 200:
            raise RuntimeError(f"Falha ao consultar WFS FUNAI ({resp.status_code}): {self.url_wfs}")

        geojson_out, df_csv = transformar_wfs_funai(resp.json())

        geojson_path = self.output_dir / "mapa_terras_indigenas.geojson"
        geojson_tmp = self.output_dir / "mapa_terras_indigenas.geojson.tmp"
        geojson_tmp.write_text(
            json.dumps(geojson_out, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        geojson_tmp.replace(geojson_path)

        csv_path = self.output_dir / "tis_poligonais.csv"
        csv_tmp = self.output_dir / "tis_poligonais.csv.tmp"
        df_csv.to_csv(csv_tmp, index=False, encoding="utf-8")
        csv_tmp.replace(csv_path)

        total = len(geojson_out["features"])
        self._registrar_proveniencia(
            {
                "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "fonte": "FUNAI_CMR_WFS",
                "url": self.url_wfs,
                "type_name": self.type_name,
                "arquivos": [geojson_path.name, csv_path.name],
                "feicoes": total,
            }
        )
        logger.info("FUNAI salva com %d feições em %s.", total, self.output_dir)
        return {"geojson": geojson_path, "csv": csv_path}
