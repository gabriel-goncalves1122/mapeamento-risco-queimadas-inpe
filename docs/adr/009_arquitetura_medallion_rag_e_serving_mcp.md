# ADR 009 — Integração de Documentos Não Estruturados (RAG) na Arquitetura Medalhão e Serving FastMCP

- **Status:** Aprovado
- **Data:** 2026-12-15

---

## 1. Contexto e Problema

Para o **SIRDA 2.0 (TCC)**, o sistema precisa incorporar normas técnicas e planos operacionais da **Defesa Civil (SEDEC/CENAD)**, **IBAMA/Prevfogo** e **ONS/ANEEL** (ex.: COBRADE, SCO/ICS, `RO-AO.BR.03`, Submódulos 2.4/2.7/5.6/6.2/6.3) em uma base **RAG (`DuckDB vss`)** servida via **FastMCP**.

A criação de um pipeline paralelo fora da Arquitetura Medalhão duplicaria lógica de proveniência, dificultaria reindexação ao trocar modelos de *embedding* e acoplaria bibliotecas pesadas de parsing de PDF ao ambiente de inferência.

---

## 2. Decisão

Seguindo as referências da indústria (Databricks Lakehouse AI, Microsoft Fabric OneLake, Dagster RAG) documentadas em [arquitetura_medallion_rag_e_ia.md](../architecture/arquitetura_medallion_rag_e_ia.md):

1. **Princípio *"Silver is the Truth, Gold is Optimized for Serving"*:**
   - **Bronze (`data/bronze/documentos/`):** PDFs/documentos originais **imutáveis** + `proveniencia.jsonl` (URL, timestamp, bytes e hash SHA-256).
   - **Prata (`data/prata/documentos/`):** texto extraído, limpo e segmentado em ***chunks* em Parquet** (`chunks_normativos.parquet`) com metadados estruturados (`doc_id`, `orgao`, `codigo_norma`, `pagina`, `secao`, `hash_conteudo`, `versao_parser`).
   - **Ouro (`data/ouro/vetorial/`):** **embeddings e índices vetoriais/full-text (`DuckDB vss` + BM25)** reconstruíveis integralmente a partir da Prata.
2. **Desacoplamento Pipeline vs. Aplicação de IA (`src/`):**
   - A preparação offline dos documentos (download, parsing, chunking e embeddings) permanece no pipeline Medalhão (`src/ingestao/`, `src/processamento/`, `src/modelagem/`) orquestrado pelo Dagster.
   - O consumo online (**FastMCP**, cliente RAG, geração de boletins SitRep e Webhooks) fica isolado em módulo próprio (`src/ia/`), conectando em modo `read_only=True` e **sem importar** bibliotecas pesadas de parsing/ETL.

---

## 3. Consequências

- **Ganhos:**
  - Trocar o modelo de *embedding* ou parâmetros do índice vetorial exige apenas reprocessar `Prata → Ouro`, sem baixar nem reparsear PDFs.
  - Ambiente de serving FastMCP mais leve, seguro (ferramentas determinísticas tipadas com Pydantic) e testável separadamente (*Execution Accuracy* e latência de retrieval).
- **Trade-offs:**
  - Exige manter um esquema explícito de metadados e hash de conteúdo na tabela de chunks da Prata.
