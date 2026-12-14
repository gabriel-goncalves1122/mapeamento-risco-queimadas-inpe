# CCO DataOps / SIRDA — Guia de Desenvolvimento (TCC 1)

Este documento orienta o desenvolvimento contínuo do projeto rumo ao **TCC 1**, refletindo a arquitetura atual do repositório, os padrões de Engenharia de Dados e as regras de execução.

---

## 🔴 Regras de Execução e Ambiente (`uv`)
1. **Nunca utilize `python`, `pytest` ou `pip` globais.**
2. Execute tudo via **Astral `uv`**:
   - ✅ `uv run python <script.py>`
   - ✅ `uv run python -m pytest` (ou `uv run python -m pytest -q`)
   - ✅ `uv run dagster dev -f src/orquestracao/dagster/repo.py`
   - ✅ `uv add <pacote>` / `uv sync`
   - ❌ Nunca use `pip install` nem importe caminhos legados (`pipelines.*`, `config.*`, `src.bronze`, `src.silver`, `src.gold`, `src.orchestration`).

---

## 🏢 Estrutura Atual do Repositório (Fluxo Sequencial)
O código-fonte em `src/` segue a sequência do pipeline; dados, infraestrutura, scripts e testes ficam desacoplados na raiz:

- **`src/core/`**: Contratos abstratos (`contracts/`), schemas Pydantic (`domain/`) e configurações/constantes (`config/`).
- **`src/ingestao/`**: Etapa 1 — Extração de fontes externas (INPE, ANEEL/ONS, FUNAI, CNES) para `data/bronze/`.
- **`src/processamento/`**: Etapa 2 — ETL de dimensões (`etl/`), motor espacial (`spatial/`), lookups (`lookups/`), processamento streaming (`streaming_processing/`), validadores (`validators/`) e utilitários (`utils/`).
- **`src/modelagem/`**: Etapa 3 — Ciência de Dados: clusterização espaço-temporal ST-DBSCAN (`dbscan/`) e centralidade de rede SIN/NetworkX (`networkx/`).
- **`src/streaming/`**: Etapa 4 — Produtores Kafka e cliente streaming (`producer_focus.py`, `producer_events.py`, `kafka_client.py`).
- **`src/orquestracao/`**: Etapa 5 — Assets e jobs do Dagster (`dagster/repo.py`).
- **`tests/`**: Suíte unificada na raiz (`tests/unit/` e `tests/integration/`), configurada em `pyproject.toml`.
- **`data/`**: Armazenamento físico Medalhão (`data/bronze/`, `data/silver/`, `data/gold/`) fora de `src/`.
- **`infra/`**: Docker, specs/perfis do Apache Druid, queries/assets do Apache Superset e Dockerfile do Dagster.
- **`scripts/`**: Scripts operacionais (`run/`, `maintenance/`, `benchmarks/`, `setup/`).
- **`docs/`**: Documentação técnica (`architecture/`, `data_dictionary/`) e documentos acadêmicos (`academic/`).

---

## 🛡️ Padrões de Engenharia de Dados (FCIS + Híbrido Polars/GeoPandas)
1. **Functional Core (Núcleo Funcional Puro)**:
   - Transformações, sanitização, cálculos matemáticos e agregações devem ser **funções puras e sem estado** (`Data In -> Data Out`), testáveis em milissegundos no `pytest` sem rede ou Docker.
   - **Vetorização obrigatória**: evite `.iterrows()`, `.itertuples()` e `.apply(..., axis=1)` sobre DataFrames grandes. Use NumPy/Pandas vetorizado ou mapeamento em $O(U)$ sobre valores únicos (`unique()` + `.map()`).
   - **Estratégia Híbrida Polars + GeoPandas**: use **`polars` (`pl.scan_csv` / `pl.read_csv`)** para leitura *lazy* e filtragem tabular de CSVs grandes (INPE, CNES) antes de converter o subconjunto filtrado para `GeoPandas`/`Pandas` nas operações geométricas (`STRtree`, `sjoin`, `sjoin_nearest`, `overlay`, `to_crs`).
   - **Proibido "Stop Writing Classes"**: não crie classes para encapsular uma única função de transformação; o módulo `.py` já é o namespace.
2. **Imperative / OO Shell (Casca de Infraestrutura)**:
   - Use POO apenas onde há estado ou ciclo de vida real: Context Managers (`__enter__`/`__exit__`) para Kafka/conexões, clientes HTTP paginados, caches espaciais (`STRtree`, `cKDTree`, `NetworkX`) e orquestradores (`ExecutablePipelineStep`, `DataValidatorBase`, `Dagster`).
   - Aplique **Inversão de Dependência (DIP)** no construtor para permitir testes unitários em memória.
3. **Bronze Imutável, Contratos e Logging**:
   - Requisições HTTP devem declarar **`timeout` explícito**, usar escrita atômica (`.tmp` + `.replace()`) e registrar histórico append-only em **`proveniencia.jsonl`**.
   - **Use `logging` (`logging.getLogger(__name__)`)** em vez de `print()` em módulos de `src/`. Nunca engula exceções (`except Exception: pass`).
   - **Snowflake / Pydantic**: tabelas Fato (`FATO_FOCOS_INCENDIO`, `FATO_EVENTOS_INCENDIO`) contêm **apenas** FKs, métricas numéricas, timestamps e geometrias — nunca strings descritivas redundantes.

---

## 🧭 Regras Especializadas (Espacial, Druid/Kafka, Superset SQL, Benchmarks e TCC 1)
- **CRS Geográfico vs Métrico**: Entradas/saídas e Deck.gl usam `EPSG:4326`; cálculos contínuos de distância e área no Brasil projetam temporariamente para `EPSG:5880` (`SIRGAS 2000 / Brazil Polyconic`).
- **Segurança Druid/Kafka (`scripts/maintenance/druid_reload/`)**: Scripts destrutivos exigem `--dry-run`, `--yes` e confirmação; nunca apague ou reingira dimensões em scripts da fato; sempre termine e resete offsets do supervisor antes de recriar tópico Kafka; valide `lag = 0`, `COUNT(*)` e `SUM(total_focos)`.
- **Superset SQL (`infra/superset/queries/`)**: Use apenas `SELECT` / `WITH ... SELECT` sobre `fato_eventos_incendio` e dimensões ativas (nunca datasources legados `fogo_eventos_stdbscan` ou `dim_rel_*`); para saúde, agregue por `fk_hospital` antes do lookup em `dim_hospitais_cnes`.
- **Benchmarks & Evidência Científica (TCC 1)**: Preserve erros, timeouts e saturação como evidência experimental em `data/results/performance/`, leia sempre metadados de `scripts/benchmarks/capacity_metadata.py` e nunca reporte métricas parciais como totais.
- **Documentação & LaTeX (TCC 1)**: Mantenha comentários explicando o *porquê* (regra INPE/ONS/CNES/CRS/Druid); em diagramas TikZ, use portas ortogonais (`.east`/`.west`), roteamento limpo sem curvas aleatórias e dimensões fixas (`minimum width`/`minimum height`).
