"""
Extrator da Malha Rodoviária Federal (SNV) via DNITCloud (`DnitRodoviasExtractor`).

Consulta o repositório público WebDAV do DNIT (`SNV Bases Geométricas (SHP)`),
baixa o pacote Shapefile mais recente, converte para GeoJSON WGS84 (`EPSG:4326`)
e persiste atomicamente em `data/bronze/dnit/mapa_rodovias_federais.geojson`.
"""
from __future__ import annotations

import datetime
import json
import logging
import re
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Callable

import geopandas as gpd
import requests

from src.core.config.constants import DNIT_DIR, EPSG_GPS
from src.core.contracts.contracts import ExecutablePipelineStep

logger = logging.getLogger(__name__)

DNIT_SHARE_TOKEN = "oTpPRmYs5AAdiNr"
URL_DNIT_WEBDAV_SHP = (
    "https://servicos.dnit.gov.br/dnitcloud/public.php/webdav/"
    "SNV%20Bases%20Geom%C3%A9tricas%20(2013-Atual)%20(SHP)/"
)


def selecionar_ultimo_zip_snv(xml_propfind: str) -> str:
    """
    Função pura (Functional Core): extrai os nomes de arquivos `.zip` do XML
    WebDAV PROPFIND e retorna o mais recente em ordem lexicográfica (ex: `202610A.zip`).
    """
    hrefs = re.findall(r"<d:href>([^<]+)</d:href>", xml_propfind)
    zips = sorted(
        {Path(h.rstrip("/")).name for h in hrefs if h.lower().endswith(".zip")}
    )
    if not zips:
        raise RuntimeError("Nenhum arquivo .zip do SNV encontrado no repositório WebDAV do DNIT.")
    return zips[-1]


def normalizar_colunas_dnit(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Função pura (Functional Core): padroniza nomes de colunas do Shapefile SNV
    para minúsculas e garante projeção `EPSG:4326`.
    """
    out = gdf.copy()
    out.columns = [c.lower() if c != "geometry" else "geometry" for c in out.columns]
    if out.crs is None:
        out = out.set_crs(epsg=EPSG_GPS)
    elif out.crs.to_epsg() != EPSG_GPS:
        out = out.to_crs(epsg=EPSG_GPS)
    return out


class DnitRodoviasExtractor(ExecutablePipelineStep[Path]):
    """Extrator OO Shell da malha rodoviária federal (SNV/DNIT)."""

    def __init__(
        self,
        output_dir: str | Path = DNIT_DIR,
        url_webdav: str = URL_DNIT_WEBDAV_SHP,
        share_token: str = DNIT_SHARE_TOKEN,
        timeout_s: float = 120.0,
        http_client: Any | None = None,
        gdf_reader: Callable[[str], gpd.GeoDataFrame] = gpd.read_file,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.url_webdav = url_webdav.rstrip("/") + "/"
        self.share_token = share_token
        self.timeout_s = timeout_s
        self._http_client = http_client or requests
        self._gdf_reader = gdf_reader

    def _registrar_proveniencia(self, registro: dict[str, Any]) -> None:
        prov_path = self.output_dir / "proveniencia.jsonl"
        with open(prov_path, "a", encoding="utf-8") as fp:
            fp.write(json.dumps(registro, ensure_ascii=False) + "\n")

    def _descobrir_ultimo_arquivo(self) -> str:
        resp = self._http_client.request(
            "PROPFIND",
            self.url_webdav,
            auth=(self.share_token, ""),
            headers={"Depth": "1"},
            timeout=self.timeout_s,
        )
        if resp.status_code not in (200, 207):
            raise RuntimeError(
                f"Falha ao listar repositório WebDAV do DNIT ({resp.status_code}): {self.url_webdav}"
            )
        return selecionar_ultimo_zip_snv(resp.text)

    def _run(self, *args: Any, **kwargs: Any) -> Path:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        nome_zip = self._descobrir_ultimo_arquivo()
        url_zip = f"{self.url_webdav}{nome_zip}"
        zip_tmp = self.output_dir / f"{nome_zip}.tmp"

        logger.info("Baixando base SNV/DNIT mais recente: %s", url_zip)
        resp = self._http_client.get(
            url_zip,
            auth=(self.share_token, ""),
            stream=True,
            timeout=self.timeout_s,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Falha ao baixar ZIP SNV do DNIT ({resp.status_code}): {url_zip}")

        with open(zip_tmp, "wb") as fp:
            if hasattr(resp, "iter_content"):
                for chunk in resp.iter_content(chunk_size=65536):
                    if chunk:
                        fp.write(chunk)
            else:
                fp.write(resp.content)

        try:
            if zipfile.is_zipfile(zip_tmp):
                with tempfile.TemporaryDirectory() as tmp_dir:
                    with zipfile.ZipFile(zip_tmp, "r") as zf:
                        zf.extractall(tmp_dir)
                    shp_files = list(Path(tmp_dir).rglob("*.shp"))
                    if not shp_files:
                        raise RuntimeError(f"Nenhum arquivo .shp encontrado dentro de {nome_zip}")
                    gdf = self._gdf_reader(str(shp_files[0]))
            else:
                gdf = self._gdf_reader(f"zip://{zip_tmp}")

            gdf = normalizar_colunas_dnit(gdf)

            destino = self.output_dir / "mapa_rodovias_federais.geojson"
            destino_tmp = self.output_dir / "mapa_rodovias_federais.geojson.tmp"
            gdf.to_file(destino_tmp, driver="GeoJSON")
            destino_tmp.replace(destino)
        finally:
            if zip_tmp.exists():
                zip_tmp.unlink()

        self._registrar_proveniencia(
            {
                "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "fonte": "DNIT_SNV_WEBDAV",
                "url": url_zip,
                "arquivo": destino.name,
                "feicoes": len(gdf),
            }
        )
        logger.info("Malha DNIT salva com %d trechos em %s.", len(gdf), destino)
        return destino
