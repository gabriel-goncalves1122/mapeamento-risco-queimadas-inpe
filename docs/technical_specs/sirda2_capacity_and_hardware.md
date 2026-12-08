# Análise de Hardware, Capacidade e Limites Operacionais (SIRDA 1.0 → 2.0)

> **Trilha Geral de Documentação**: [Portal Técnico (`docs/technical_specs/README.md`)](README.md) | [Hardware Base IC (`hardware_specs.md`)](hardware_specs.md) | [Análise Docker (`docker_analysis.md`)](docker_analysis.md)

Este documento registra o levantamento real de hardware da estação de desenvolvimento/validação do TCC, o orçamento computacional da stack conteinerizada definida em [`docker-compose.yaml`](../../docker-compose.yaml), o custo estimado dos novos módulos do **SIRDA 2.0** e os limites operacionais para ensaios de robustez sob **equipamento escasso**.

---

## 1. Comparativo de Hardware: Origem da IC vs. Estação Atual do TCC

| Recurso | Ambiente Original (IC — SIRDA 1.0) | Estação Atual (TCC — Medição em 08/12/2026) | Implicação para o SIRDA 2.0 |
| :--- | :--- | :--- | :--- |
| **CPU** | Intel Core i5-1135G7 (4C / 8T) | **Intel Core i7-14700 (20C / 28T)** | Folga ampla para paralelismo Docker + DuckDB. |
| **Memória RAM** | 7,5 GiB (~8 GB) | **31,68 GiB (~32 GB)** (~16,2 GiB livres em uso típico) | Sem `.wslconfig`, o WSL2 pode consumir até ~50% da RAM do host (~16 GB). |
| **GPU / VRAM** | Gráficos integrados | **NVIDIA RTX A400 — 4.094 MiB (~4 GB VRAM)** (~2,95 GB livres) + Intel UHD 770 | **Gargalo primário de IA local**: cabe modelo compacto 3B–4B Q4, mas **não cabe 7B/8B+** integralmente na VRAM. |
| **Armazenamento** | 52 GB (Ubuntu x86_64) | **Partição `C:` com 722,44 GB livres** (197,8 GB usados) | `data/bronze/` atual ocupa apenas **3,68 MB**; folga ampla para GeoParquet e caches. |

---

## 2. Orçamento Real da Stack Atual (`docker-compose.yaml`)

### 2.1 Serviços Fixos Declarados

| Serviço | Papel | Limite vCPU | Limite RAM |
| :--- | :--- | :---: | :---: |
| `zookeeper-kafka` | Coordenação do Kafka | 0,25 | 256 MB |
| `kafka` | Mensageria de streaming | 0,75 | 512 MB |
| `postgres` | Metastore Druid/Superset | 0,50 | 256 MB |
| `coordinator` | Coordenação de segmentos/lookups Druid | 0,50 | 384 MB |
| `router` | Gateway HTTP unificado Druid | 0,25 | 384 MB |
| `middlemanager` | Ingestão contínua Kafka → Druid | 1,00 | 1.024 MB |
| `superset` | Dashboards e SQL Lab | 1,00 | 768 MB |
| `dagster` | Orquestração (`dagster dev`) | 0,75 | **256 MB** |
| **Subtotal Fixo** | **8 contêineres** | **5,00 vCPUs** | **3.840 MB (~3,75 GB)** |

### 2.2 Total por Perfil do Apache Druid (`infra/druid/profiles/` e `capacity_metadata.py`)

Somando `broker` + `historical` sobre o subtotal fixo:

| Perfil Druid | `broker` + `historical` | Total da Stack (`docker-compose.yaml`) | Comportamento Observado ([`capacity_metadata.py`](../../scripts/benchmarks/capacity_metadata.py)) |
| :--- | :---: | :---: | :--- |
| **`scenario_01_baseline`** (padrão compose) | +2,00 vCPUs / +1,50 GB (compose) ou +2,0 GB (metadata) | **7,00 vCPUs / ~5,25–5,75 GB** | Menor consumo; satura prematuramente em joins concorrentes. |
| **`scenario_02_balanced`** | +3,00 vCPUs / +3,00 GB | **8,00 vCPUs / ~6,75 GB** | Uso diário; melhora QPS em concorrência 2, mas ainda falha em concorrência 4. |
| **`scenario_03_query_heavy`** | +4,00 vCPUs / +4,00 GB | **9,00 vCPUs / ~7,75 GB** | Único perfil estável em concorrência 4; ainda conservador para nós de 8 vCPUs / 8 GB. |

---

## 3. Custo Adicional Previsto para o SIRDA 2.0

| Módulo Novo | Consumo Estimado | Risco / Restrição | Mitigação Recomendada |
| :--- | :---: | :--- | :--- |
| **DuckDB (`spatial` + `h3` + `vss`)** | 0,5 – 2,0 GB RAM (controlável) | Competição de RAM se rodar sem teto junto com o Druid. | Fixar `SET memory_limit='1500MB'` e `threads=4` em lote sobre `GeoParquet`. |
| **Elipses de Vento + MapBiomas** | < 1,0 GB RAM (vetorizado) | Download/I/O elevado caso baixe grades globais sem recorte espacial. | Filtrar previamente por BBox/UF e janela anual antes da persistência. |
| **FastMCP + Webhooks + PDF** | 150 – 300 MB RAM | Custo baixo; apenas cliente HTTP/MCP e renderização PDF. | Execução assíncrona com *cooldown* por evento. |
| **Embeddings locais (`vss`)** | 150 – 600 MB (RAM/VRAM) | Baixo impacto em CPU (i7-14700) ou na RTX A400. | Modelos compactos (`all-MiniLM-L6-v2` ou `nomic-embed-text`). |
| **Inferência LLM (ponto crítico)** | **API:** ~50 MB RAM<br>**Local 3B–4B (Q4):** ~2,5–3,2 GB VRAM<br>**Local 7B–8B (Q4):** ~5,5–7,0 GB | **7B/8B+ excede os 4 GB da RTX A400**, causando *spill* via PCIe para RAM e queda severa de tokens/s. | Usar modelos **3B–4B Q4** para testes locais na RTX A400 e **API externa** para baseline *frontier*. |

---

## 4. Quatro Pontos de Ruptura ("No Limite do Funcionável")

1. **Risco de OOM no contêiner `dagster` (`memory: 256M`):**
   O [`docker-compose.yaml`](../../docker-compose.yaml#L305-L308) limita o `dagster` a **256 MB**. Executar `MotorEspacial` (`GeoPandas` + `STRtree` + `h3` + `DuckDB`) dentro do contêiner causará **OOMKill (Exit 137)**. Recomenda-se elevar o limite do `dagster` para **1,5–2,0 GB** quando executar assets pesados no contêiner, ou manter execução em lote no host com `memory_limit` explícito no DuckDB.
2. **Inviabilidade de Apache Airflow paralelo em hardware escasso:**
   Embora citado como opção avaliável no plano de trabalho, subir **Apache Airflow** completo (webserver + scheduler + worker + triggerer + metadados) adiciona **2,5 a 4,0 GB de RAM**, inviabilizando rodar em conjunto com Druid + Superset em cenários de 8–12 GB. **Manter apenas Dagster** preserva a viabilidade em infraestrutura pública modesta.
3. **Saturação de CPU/Buffers no Druid `Baseline`:**
   Sob concorrência $\ge 2$, `scenario_01_baseline` atinge saturação antes dos demais perfis, conforme já registrado em `capacity_metadata.py`.
4. **Estouro de VRAM na RTX A400 com contexto longo + Text-to-SQL:**
   Schemas Snowflake extensos + exemplos *few-shot* + histórico RAG aumentam o *KV-cache*. Em GPU de 4 GB, apenas modelos quantizados **3B–4B** operam integralmente em VRAM sem degradação de latência por troca CPU↔GPU.

---

## 5. Regime de Teste "Borda Escassa" (Robustez no TCC 2)

Para validar cientificamente que a arquitetura funciona mesmo sob recursos limitados de sala de crise:

1. **Teto controlado de infraestrutura:** configurar `.wslconfig` no Windows (ex.: `memory=8GB` ou `10GB`, `processors=8`) ao simular servidor modesto, com Druid em `scenario_01_baseline` ou `scenario_02_balanced` (~5,3–6,8 GB).
2. **Processamento analítico *out-of-core*:** travar DuckDB em `memory_limit='1GB'` para provar joins H3 estáveis sem explosão de RAM.
3. **Experimento cruzado de modelos (Pequeno Local vs. Frontier API):** avaliar nas 30 perguntas do benchmark um modelo **3B–4B local (cabendo nos 4 GB da RTX A400)** contra um **modelo grande via API**. Como indica a literatura recente (*Model Demotion* via MCP em `arXiv:2608.22063`), espera-se que ferramentas tipadas FastMCP sustentem alta acurácia mesmo no modelo 3B local, onde o Text-to-SQL livre colapsa.
