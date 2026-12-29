# CCO DataOps / SIRDA — Sistema de Inteligência e Resposta a Desastres Ambientais

![Version](https://img.shields.io/badge/version-v2.0-success?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white&style=flat-square)
![uv](https://img.shields.io/badge/uv-Astral-purple?style=flat-square)
![Polars](https://img.shields.io/badge/Polars-Vectorized-CD792C?style=flat-square)
![Apache Kafka](https://img.shields.io/badge/Apache_Kafka-Streaming-black?logo=apachekafka&logoColor=white&style=flat-square)
![Apache Druid](https://img.shields.io/badge/Apache_Druid-34.0-cyan?logo=apache&logoColor=white&style=flat-square)
![Apache Superset](https://img.shields.io/badge/Apache_Superset-BI-red?logo=apache&logoColor=white&style=flat-square)
![Dagster](https://img.shields.io/badge/Dagster-Orchestration-blue?style=flat-square)

Plataforma de **Engenharia e Ciência de Dados** em lote e *streaming* para monitoramento de queimadas no Brasil e avaliação de risco sobre infraestruturas críticas: **Sistema Interligado Nacional (ONS/ANEEL)**, **Terras Indígenas (FUNAI)**, **Rodovias Federais (DNIT)** e **Rede Hospitalar (CNES/DATASUS)** — agora em evolução para o **SIRDA 2.0 (TCC UNIFEI)** com dados meteorológicos de **ventos (INMET e NASA POWER)**, indexação hexagonal **Uber H3**, **DuckDB** e **RAG / FastMCP**.

Projetada sob **Arquitetura Medalhão (`Bronze → Prata → Ouro`)**, modelagem dimensional **Snowflake** e padrão **Functional Core, Imperative/OO Shell (FCIS)**.

---

## Arquitetura End-to-End

```mermaid
flowchart LR
    F["8 Fontes Oficiais\nINPE · ANEEL · FUNAI\nDNIT · CNES · IBGE\nINMET · NASA POWER"] --> B["Bronze (data/bronze/)\nDados brutos imutáveis\n+ proveniencia.jsonl"]
    B --> P["Prata (data/prata/)\nPolars + GeoPandas (EPSG:5880)\nDimensões + Fatos Parquet"]
    P --> O["Ouro (data/ouro/)\nST-DBSCAN + NetworkX SIN\n(Evolução: H3 · Elipses · RAG)"]
    O --> K["Apache Kafka\nDual-Branch Streaming"]
    K --> D["Apache Druid 34.0\nOLAP + 23 URI Lookups"]
    D --> S["Apache Superset\nDashboards & Deck.gl"]
    O -.-> DAG["Apache Dagster\nOrquestração Declarativa"]
```

---

## Fontes de Dados Integradas (`data/bronze/`)

| Fonte | Domínio | Formato / Protocolo | Camada Prata Gerada |
| :--- | :--- | :--- | :--- |
| **INPE (BDQueimadas)** | Focos de calor e FRP (2024–presente) | CSV mensal via HTTP Dataserver | `data/prata/focos/fato_inpe_focos.parquet` |
| **ANEEL / ONS (SIGEL)** | Linhas de transmissão, subestações e sistemas isolados | ArcGIS REST GeoJSON (paginado) | `dim_ons_*.parquet` / `.csv` |
| **FUNAI** | Terras Indígenas homologadas e em estudo | GeoServer / GeoJSON | `dim_terras_indigenas.parquet` / `.csv` |
| **DNIT** | Malha de rodovias federais (SNV) | Shapefile / GeoJSON | `dim_rodovias_federais.parquet` / `.csv` |
| **CNES / DATASUS** | Hospitais e estabelecimentos de saúde | CSV relacional (`;`) | `dim_hospitais_cnes.parquet` / `.csv` |
| **IBGE** | Malha municipal e coordenadas | API / Shapefile | `dim_municipios_coordenadas.parquet` / `.csv` |
| **INMET** | Estações automáticas e séries horárias de vento/rajada (2024–2026) | JSON (`/estacoes/T`) + ZIP/CSV | `dim_estacoes_inmet.parquet`, `fato_vento_inmet.parquet` |
| **NASA POWER** | Vento (`WS10M`/`WD10M`), umidade e temperatura em grade $0{,}5^\circ \times 0{,}625^\circ$ | REST JSON (sem token) | `fato_vento_nasa_power.parquet` |

> **CRS:** Entradas, saídas e visualização (Deck.gl) em `EPSG:4326`; cálculos métricos de distância e área em `EPSG:5880` (`SIRGAS 2000 / Brazil Polyconic`).  
> **Ventos:** Ambas as tabelas convertem direção meteorológica (*from*) para direção de propagação (*downwind*: $+180^\circ \bmod 360^\circ$).

---

## Estrutura do Repositório

```text
.
├── src/
│   ├── core/                # Constantes, settings, contratos OO e schemas Pydantic (Snowflake)
│   ├── ingestao/            # Etapa 1 (Bronze): extratores HTTP/API (INPE, ANEEL, FUNAI, DNIT, CNES, IBGE, INMET, NASA POWER)
│   ├── processamento/       # Etapa 2 (Prata): etl/, espacial/ (STRtree), lookups/, processamento_streaming/, validadores/, utils/
│   ├── modelagem/           # Etapa 3 (Ouro): clusterização ST-DBSCAN (dbscan/) e centralidade SIN (networkx/)
│   ├── streaming/           # Etapa 4: cliente Kafka e produtores de focos/eventos
│   ├── orquestracao/        # Etapa 5: assets e jobs do Apache Dagster
│   └── eda/                 # Scripts de análise exploratória dos dados INPE
├── data/                    # Armazenamento físico Medalhão (bronze/, prata/, ouro/) — fora do Git
├── infra/                   # Dockerfiles, specs/perfis Apache Druid e assets Apache Superset (.zip)
├── scripts/                 # Scripts operacionais (run/00..05, maintenance/, benchmarks/, setup/)
├── tests/                   # Suíte unificada (unit/ e integration/)
└── docs/                    # Arquitetura, ADRs, dicionários, benchmarks, TCC e guia Medallion + RAG
```

---

## Guia Rápido de Execução (`uv`)

> Todas as execuções Python devem usar **Astral `uv`** (nunca `python`, `pip` ou `pytest` globais).

### 1. Ambiente e Testes
```bash
uv sync
uv run python -m pytest tests/unit -q
```

### 2. Pipeline Completo com Reset Docker (`Git Bash / MINGW64`)
```bash
docker compose down -v && \
bash scripts/run/00_ingestao_bronze.sh && \
bash scripts/run/01_etl_lote.sh && \
bash scripts/run/02_modelos_ciencia.sh && \
bash scripts/run/03_docker_kafka.sh && \
bash scripts/run/04_druid_dimensoes.sh && \
bash scripts/run/05_streaming_eventos.sh
```
*(Para preservar a Bronze já baixada, remova a linha `00_ingestao_bronze.sh`.)*

### 3. Execução Individual de Módulos (Bronze → Prata → Ouro)
```bash
# Dimensões territoriais/infraestrutura + QA e Fato INPE limpa
uv run python -m src.processamento.etl.executar_etl
uv run python -m src.processamento.etl.fato_inpe_focos

# Ventos (execuções independentes na Bronze e na Prata)
uv run python -m src.ingestao.extratores.extrator_inmet
uv run python -m src.ingestao.extratores.extrator_nasa_power
uv run python -m src.processamento.etl.fato_vento_inmet
uv run python -m src.processamento.etl.fato_vento_nasa_power

# Modelagem: centralidade de rede SIN (NetworkX) e eventização ST-DBSCAN
uv run python -m src.modelagem.networkx.network_builder
uv run python -m src.modelagem.dbscan.eventizador

# Validadores de integridade das dimensões
uv run python -m src.processamento.validadores.integridade_dimensoes
uv run python -m src.processamento.validadores.joins_hospital_municipio
```

### 4. Orquestração Dagster e Portas dos Serviços
```bash
uv run dagster dev -f src/orquestracao/dagster/repo.py
```

| Serviço | URL Local | Observação |
| :--- | :--- | :--- |
| **Apache Dagster UI** | `http://localhost:3000` | Grafo de assets e execuções |
| **Apache Druid Router / Console** | `http://localhost:8888` | Console web, supervisors e API SQL |
| **Apache Druid Broker (SQL)** | `http://localhost:8082` | Endpoint `/druid/v2/sql` |
| **Apache Superset** | `http://localhost:8088` | Padrão: `admin` / `admin` |

---

## Mapa de Documentação

### Núcleo Técnico e Arquitetura
- **Portal Geral:** [`docs/README.md`](docs/README.md)
- **Trilha de Arquitetura (`01..06`):** [`docs/architecture/index.md`](docs/architecture/index.md)
- **Arquitetura Medallion + RAG / FastMCP:** [`docs/architecture/arquitetura_medallion_rag_e_ia.md`](docs/architecture/arquitetura_medallion_rag_e_ia.md)
- **ADRs (Decisões de Arquitetura):** [`docs/adr/README.md`](docs/adr/README.md)
- **Dicionários de Dados:** [`docs/data_dictionary/index.md`](docs/data_dictionary/index.md)
- **Benchmarks e Capacidade Druid:** [`docs/performance/README.md`](docs/performance/README.md)
- **Infraestrutura e Scripts:** [`infra/README.md`](infra/README.md) · [`scripts/README.md`](scripts/README.md)

### Documentação por Módulo (`src/`)
[`core`](src/core/README.md) · [`ingestao`](src/ingestao/README.md) ([fontes/APIs](src/ingestao/FONTES_E_APIS.md)) · [`processamento`](src/processamento/README.md) ([etl](src/processamento/etl/README.md), [espacial](src/processamento/espacial/README.md), [streaming_processing](src/processamento/processamento_streaming/README.md), [validadores](src/processamento/validadores/README.md), [utils](src/processamento/utils/README.md)) · [`streaming`](src/streaming/README.md) · [`orquestracao`](src/orquestracao/README.md)

### Produção Científica & TCC (SIRDA 2.0)
- **Portal Acadêmico (IC, Artigo SBC, Pôster):** [`docs/academic/README.md`](docs/academic/README.md)
- **Portal do TCC / TFG:** [`docs/academic/tcc/README.md`](docs/academic/tcc/README.md)
- **Corpus Normativo (Defesa Civil, MIF e ONS/ANEEL):** [`08_corpus_normativo_defesa_civil_e_ons.md`](docs/academic/tcc/propostas_evolucao/08_corpus_normativo_defesa_civil_e_ons.md)
- **Catálogo Verificado de Ventos e Biomas:** [`09_fontes_ventos_e_biomas_brasil.md`](docs/academic/tcc/propostas_evolucao/09_fontes_ventos_e_biomas_brasil.md)

---

*Projeto desenvolvido por Gabriel Gonçalves Sampaio no âmbito de Iniciação Científica e Trabalho de Conclusão de Curso em Engenharia de Computação — Universidade Federal de Itajubá (UNIFEI).*
