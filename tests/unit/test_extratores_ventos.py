"""Testes unitários offline para os extratores de ventos da Camada Bronze (INMET e NASA POWER)."""
from __future__ import annotations

import datetime
import json
from pathlib import Path
from typing import Any

import polars as pl

from src.ingestao.extratores.extrator_inmet import (
    DEFAULT_INMET_HEADERS,
    InmetVentosExtractor,
    gerar_anos_inmet,
)
from src.ingestao.extratores.extrator_nasa_power import (
    NasaPowerVentosExtractor,
    PontoColeta,
    extrair_pontos_grade_queimadas,
    montar_params_nasa_power,
    resolver_nome_arquivo_nasa_power,
)


class _FakeResponse:
    def __init__(self, content: bytes = b"ok", text: str = "{}") -> None:
        self._content = content
        self.text = text

    def raise_for_status(self) -> None:
        return None

    def iter_content(self, chunk_size: int = 65536):
        yield self._content


class _FakeHttpClient:
    def __init__(self, content: bytes = b"zip-bytes", text: str = '{"properties":{}}') -> None:
        self.calls: list[dict[str, Any]] = []
        self._content = content
        self._text = text

    def get(self, url: str, **kwargs: Any) -> _FakeResponse:
        self.calls.append({"url": url, **kwargs})
        return _FakeResponse(content=self._content, text=self._text)


def test_gerar_anos_inmet_functional_core() -> None:
    assert gerar_anos_inmet(2024, 2026) == [2024, 2025, 2026]
    assert gerar_anos_inmet(2026, 2024) == []


def test_inmet_extractor_baixa_estacoes_e_anos_com_idempotencia(tmp_path: Path) -> None:
    ano_corrente = datetime.date.today().year
    ano_anterior = ano_corrente - 1

    # Pré-popula arquivo do ano anterior para validar idempotência (não deve baixar novamente)
    arquivo_anterior = tmp_path / f"inmet_dados_historicos_{ano_anterior}.zip"
    arquivo_anterior.write_bytes(b"existente")

    fake_http = _FakeHttpClient(content=b"conteudo-novo")
    extrator = InmetVentosExtractor(
        output_dir=tmp_path,
        ano_inicio=ano_anterior,
        ano_fim=ano_corrente,
        baixar_estacoes=True,
        pular_existentes=True,
        atualizar_ano_corrente=True,
        http_client=fake_http,
    )

    arquivos = extrator.execute()

    assert len(arquivos) == 3  # estacoes + ano_anterior + ano_corrente
    assert (tmp_path / "estacoes_automaticas.json").exists()
    assert arquivo_anterior.read_bytes() == b"existente"
    assert (tmp_path / f"inmet_dados_historicos_{ano_corrente}.zip").read_bytes() == b"conteudo-novo"

    # Apenas 2 requisições HTTP: estacoes + ano_corrente (ano_anterior foi pulado)
    assert len(fake_http.calls) == 2
    for call in fake_http.calls:
        assert call["headers"] == DEFAULT_INMET_HEADERS
        assert call["timeout"] == 60.0

    # Verifica proveniencia.jsonl
    linhas = (tmp_path / "proveniencia.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(linhas) == 2
    assert json.loads(linhas[0])["fonte"] == "inmet_estacoes_automaticas"
    assert json.loads(linhas[1])["fonte"] == f"inmet_historico_{ano_corrente}"


def test_nasa_power_funcoes_puras() -> None:
    ponto = PontoColeta("itajuba", -22.426, -45.453)
    params = montar_params_nasa_power(ponto, "20240101", "20240110")

    assert params["parameters"] == "WS10M,WD10M,RH2M,T2M"
    assert params["latitude"] == -22.426
    assert params["longitude"] == -45.453
    assert params["format"] == "JSON"
    assert resolver_nome_arquivo_nasa_power("Itajuba Centro", "20240101", "20240110") == (
        "nasa_power_itajuba_centro_20240101_20240110.json"
    )


def test_nasa_power_extractor_independente_e_idempotente(tmp_path: Path) -> None:
    ponto_1 = PontoColeta("corumba", -19.009, -57.653)
    ponto_2 = PontoColeta("palmas", -10.184, -48.334)

    # Pré-popula ponto_1 para validar idempotência
    existente = tmp_path / "nasa_power_corumba_20240101_20240105.json"
    existente.write_text('{"cached": true}', encoding="utf-8")

    fake_http = _FakeHttpClient(text='{"properties": {"parameter": {"WS10M": {}}}}')
    extrator = NasaPowerVentosExtractor(
        pontos=[ponto_1, ponto_2],
        data_inicio="20240101",
        data_fim="20240105",
        output_dir=tmp_path,
        pular_existentes=True,
        rate_limit_s=0.0,
        http_client=fake_http,
    )

    arquivos = extrator.execute()

    assert len(arquivos) == 2
    assert existente.read_text(encoding="utf-8") == '{"cached": true}'
    assert (tmp_path / "nasa_power_palmas_20240101_20240105.json").exists()
    assert len(fake_http.calls) == 1
    assert fake_http.calls[0]["params"]["longitude"] == -48.334

    linhas = (tmp_path / "proveniencia.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(linhas) == 1
    assert json.loads(linhas[0])["codigo_ponto"] == "palmas"


def test_extrair_pontos_grade_queimadas_quantiza_e_ordena(tmp_path: Path) -> None:
    parquet_path = tmp_path / "focos.parquet"
    df = pl.DataFrame(
        {
            "latitude": [-10.05, -10.10, -10.12, -22.40],
            "longitude": [-48.10, -48.15, -48.20, -45.60],
        }
    )
    df.write_parquet(parquet_path)

    pontos = extrair_pontos_grade_queimadas(parquet_path, limite_pontos=2)

    assert len(pontos) == 2
    # Célula (-10.0, -48.125) teve 3 focos e deve vir primeiro
    assert pontos[0].latitude == -10.0
    assert pontos[0].longitude == -48.125
