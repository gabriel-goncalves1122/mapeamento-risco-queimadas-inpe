"""Testes unitários offline para a limpeza Silver de ventos (INMET e NASA POWER)."""
from __future__ import annotations

from src.processamento.etl.fato_vento_inmet import limpar_csv_inmet, limpar_estacoes_inmet
from src.processamento.etl.fato_vento_nasa_power import limpar_json_nasa_power


def test_limpar_estacoes_inmet() -> None:
    registros = [
        {
            "CD_ESTACAO": "A001",
            "SG_ESTADO": "DF",
            "DC_NOME": "BRASILIA",
            "VL_LATITUDE": "-15,789444",
            "VL_LONGITUDE": "-47,925833",
            "VL_ALTITUDE": "1160,96",
            "CD_SITUACAO": "Operante",
        }
    ]
    df = limpar_estacoes_inmet(registros)
    assert df.height == 1
    assert df["codigo_estacao"][0] == "A001"
    assert round(df["latitude"][0], 3) == -15.789


def test_limpar_csv_inmet_converte_virgula_e_direcao() -> None:
    csv_exemplo = (
        "REGIAO:;CO\n"
        "UF:;DF\n"
        "ESTACAO:;BRASILIA\n"
        "CODIGO (WMO):;A001\n"
        "LATITUDE:;-15,789\n"
        "LONGITUDE:;-47,925\n"
        "ALTITUDE:;1160\n"
        "DATA DE FUNDACAO:;07/05/00\n"
        "Data;Hora UTC;TEMPERATURA DO AR - BULBO SECO, HORARIA (°C);UMIDADE RELATIVA DO AR, HORARIA (%);VENTO, DIRECAO HORARIA (gr) (° (gr));VENTO, RAJADA MAXIMA (m/s);VENTO, VELOCIDADE HORARIA (m/s);\n"
        "2026/01/01;0000 UTC;19,9;92;90;4,5;2,0;\n"
        "2026/01/01;0100 UTC;18,5;95;305;1,8;;\n"
    ).encode("latin1")

    df = limpar_csv_inmet(csv_exemplo, codigo_estacao="A001")

    assert df.height == 1  # Segunda linha sem velocidade deve ser filtrada
    assert df["vento_velocidade_ms"][0] == 2.0
    assert df["vento_velocidade_kmh"][0] == 7.2
    assert df["vento_direcao_origem_graus"][0] == 90.0
    assert df["vento_direcao_propagacao_graus"][0] == 270.0


def test_limpar_json_nasa_power_trata_sentinela_e_direcao() -> None:
    payload = {
        "geometry": {"coordinates": [-48.125, -10.0, 250.0]},
        "properties": {
            "parameter": {
                "WS10M": {"2024010100": 5.0, "2024010101": -999.0},
                "WD10M": {"2024010100": 270.0, "2024010101": -999.0},
                "RH2M": {"2024010100": 65.0, "2024010101": -999.0},
                "T2M": {"2024010100": 28.5, "2024010101": -999.0},
            }
        },
    }

    df = limpar_json_nasa_power(payload, codigo_ponto="grid_m10.000_m48.125")

    assert df.height == 1
    assert df["vento_velocidade_ms"][0] == 5.0
    assert df["vento_velocidade_kmh"][0] == 18.0
    assert df["vento_direcao_origem_graus"][0] == 270.0
    assert df["vento_direcao_propagacao_graus"][0] == 90.0
