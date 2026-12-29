# ADR 001: Layout Semântico Desacoplado no Monorepo Python

* **Status:** Aprovado
* **Data:** 2026-11-03 *(atualizado em 2026-12-29 para o layout sequencial PT-BR)*
* **Decisores:** Engenharia de Dados CCO-DataOps

---

## 1. Contexto

Historicamente, o repositório possuía uma estrutura fragmentada originada de protótipos procedurais:
* Códigos das etapas conviviam em `pipelines/bronze`, `pipelines/silver` e `pipelines/gold`.
* Havia redundância de subpastas (como `pipelines/silver/src/etl_dimensions/`).
* Configurações estavam soltas na raiz em `config/`.
* Módulos de infraestrutura Docker e testes estavam em `infrastructure/`.
* Scripts utilitários tinham nomes genéricos como `scripts/etapas/` e `scripts/performance/`.

Essa distribuição gerava ambiguidades de importação (`ModuleNotFoundError`), inconsistência em caminhos relativos ao executar scripts via CLI ou Dagster e dificuldade de isolamento de testes unitários.

---

## 2. Decisão

Adotamos a padronização **Semantic Root-Clean Layout** em **fluxo sequencial PT-BR** para o monorepo Python:

1. **Raiz Única de Aplicação (`src/`)**:
   - Todo código Python executável de negócio reside sob `src/`.
   - Divisão sequencial por responsabilidade (sem misturar nomes físicos de armazenamento em `src/`):
     - `src/core/` (contratos, schemas Pydantic e configurações);
     - `src/ingestao/` (Etapa 1 — extratores HTTP/API para a Bronze);
     - `src/processamento/` (Etapa 2 — `etl/`, `espacial/`, `lookups/`, `processamento_streaming/`, `validadores/`, `utils/`);
     - `src/modelagem/` (Etapa 3 — ST-DBSCAN e centralidade NetworkX);
     - `src/streaming/` (Etapa 4 — cliente Kafka e produtores);
     - `src/orquestracao/` (Etapa 5 — assets e jobs Dagster);
     - `src/eda/` (análises exploratórias).
2. **Desacoplamento de Dados e Testes na Raiz**:
   - Armazenamento físico Medalhão exclusivamente em `data/` (`data/bronze/`, `data/prata/`, `data/ouro/`), fora de `src/`.
   - Suíte unificada de testes na raiz em `tests/` (`tests/unit/` e `tests/integration/`).
3. **Isolamento de Infraestrutura e Ferramental**:
   - Serviços conteinerizados em `infra/` (`infra/druid/`, `infra/superset/`, `infra/dagster/`).
   - Scripts de linha de comando em `scripts/run/`, `scripts/benchmarks/`, `scripts/maintenance/` e `scripts/setup/`.
4. **Convenção Explícita de Importação**:
   - Todos os módulos utilizam imports absolutos iniciados pelo pacote raiz: `from src.core...`, `from src.ingestao...`, `from src.processamento...`, `from src.modelagem...`, `from src.streaming...`.

---

## 3. Consequências

### Positivas
* **Previsibilidade e Legibilidade**: Clareza imediata sobre o fluxo do pipeline apenas pela árvore de diretórios.
* **Descoberta Determinística de Testes**: O `pytest` varre `tests/` na raiz sem colisões de nomes.
* **Compatibilidade com Astral `uv`**: Resolução uniforme de pacotes tanto em desenvolvimento local quanto em contêineres Docker.

### Negativas / Trade-offs
* Volumes do Docker Compose mapeiam `./data/prata:/opt/data/silver` e `./data/ouro:/opt/data/gold` para manter compatibilidade com os *specs* existentes do Druid.
