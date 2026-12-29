# Arquitetura de Referência: Data Lakehouse (Medallion) + RAG + Agentes/MCP

Este guia consolida as diretrizes práticas da indústria (Databricks Lakehouse AI, Microsoft Fabric/Azure RAG, Dagster Pipelines) aplicadas à realidade do projeto **SIRDA 2.0** (Python, Polars, DuckDB `spatial`/`h3`/`vss`, Apache Druid, Kafka, FastMCP).

---

## 1. Princípio Central: "Silver is the Truth, Gold is Optimized for Serving"

Em projetos modernos que combinam **Engenharia de Dados (Batch/Streaming)** e **Inteligência Artificial (RAG/MCP)**, documentos não estruturados (PDFs, normas técnicas, manuais) **não criam um pipeline paralelo** — eles entram no mesmo fluxo imutável da **Arquitetura Medalhão**:

| Camada | Dados Tabulares / Geoespaciais | Documentos Não Estruturados (RAG) | Regra de Imutabilidade |
| :--- | :--- | :--- | :--- |
| **Bronze (`data/bronze/`)** | CSV, GeoJSON, ZIP, Parquet bruto da API/S3 | **PDFs, HTMLs, DOCX originais** (`data/bronze/documentos/`) + `proveniencia.jsonl` (URL, timestamp, hash, bytes) | **100% imutável**; nunca editar manualmente. |
| **Prata (`data/prata/`)** | Tabelas limpas, tipadas e validadas em **Parquet** (ex.: `fato_inpe_focos.parquet`, `fato_vento_nasa_power.parquet`) | **Texto extraído, limpo e quebrado em *chunks*** em **Parquet** (`data/prata/documentos/chunks_normativos.parquet`) com metadados (`doc_id`, `orgao`, `pagina`, `secao`, `hash_chunk`, `versao_parser`) | **"Silver is the truth"**: se o modelo de embedding ou banco vetorial mudar, reconstrói-se a Ouro a partir da Prata sem reprocessar PDFs. |
| **Ouro (`data/ouro/`)** | Fatos/Dimensões analíticas, clusters ST-DBSCAN, centralidade NetworkX, células H3 | **Embeddings + Índice Vetorial & Full-Text** (`DuckDB vss` + BM25) prontos para *serving* (`data/ouro/vetorial/`) | **"Optimized for serving"**: estruturado para baixa latência nas consultas do Superset, Druid e FastMCP. |

---

## 2. Separação de Código em `src/`: Pipeline vs. Aplicação de IA

Regra de ouro observada em arquiteturas reais (Databricks AI Cookbook, Dagster RAG, `databricks-medallion-rag`): **quem prepara o dado não deve ficar acoplado a quem consome o dado em tempo real**.

```text
src/
├── core/            # Contratos Pydantic, constantes de caminho, logging (fonte única de verdade)
├── ingestao/        # Bronze: extratores HTTP/S3 (tabulares, geoespaciais e PDFs para RAG)
├── processamento/   # Prata: limpeza vetorizada (Polars), chunking de PDFs, motor espacial/H3
├── modelagem/       # Ouro (Batch): ST-DBSCAN, NetworkX, geração de embeddings e carga DuckDB vss
├── streaming/       # Ouro (Tempo Real): produtores Kafka -> Apache Druid
├── ia/              # Serving / Consumo IA (DESACOPLADO): servidor FastMCP, cliente RAG, SitRep, Webhooks
└── orquestracao/    # Dagster: orquestra ingestao -> processamento -> modelagem
```

### Por que separar `src/ia/` do pipeline Medalhão?
1. **Isolamento de dependências**: o ambiente de inferência/MCP (`src/ia/`) **não** precisa importar bibliotecas pesadas de parsing de PDF, GeoPandas ou PyTorch de ingestão — ele apenas vetoriza a query e consulta o índice Ouro (`DuckDB vss`) ou o Druid/DuckDB via SQL determinístico.
2. **Reprodutibilidade (FCIS)**: parsing e chunking em `src/processamento/` são funções puras (`texto -> list[Chunk]`), testáveis em milissegundos no `pytest`.
3. **Observabilidade**: métricas de pipeline (throughput, cobertura, contratos) ficam isoladas das métricas de IA (*Execution Accuracy*, latência de retrieval, taxa de alucinação).

---

## 3. Boas Práticas Obrigatórias de Implementação

1. **Chunking com Metadados Ricos na Prata**: nunca salve apenas texto solto; todo chunk deve carregar `fonte`, `orgao`, `codigo_norma`, `pagina`, `secao`, `hash_conteudo` e `data_extracao`.
2. **Idempotência por Hash**: calcule SHA-256 do PDF na Bronze e do texto na Prata para evitar gerar embeddings duplicados quando um documento não mudou.
3. **Interface de Serving Tipada (FastMCP)**: exponha ferramentas determinísticas com contratos Pydantic claros em vez de dar acesso irrestrito de escrita ao LLM.
4. **Configuração Centralizada**: parâmetros de chunking (`chunk_size`, `overlap`), modelo de embedding e caminhos de índice ficam centralizados em `src/core/config/` para evitar divergência entre indexação (Ouro) e consulta (`src/ia/`).
