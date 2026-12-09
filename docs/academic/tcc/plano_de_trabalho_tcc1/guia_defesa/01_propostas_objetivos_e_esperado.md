# 01 — Propostas, Objetivos e Resultados Esperados (SIRDA 2.0)

## 1. Qual é a grande proposta do TCC?
Na Iniciação Científica (**SIRDA 1.0**), você construiu um pipeline que recebe focos de satélite do INPE, cruza em memória com 6 malhas governamentais (Terras Indígenas, Hospitais, Rodovias, Municípios, Linhas de Transmissão e Subestações), agrupa focos próximos em incêndios (ST-DBSCAN) e exibe em dashboards (Kafka → Apache Druid → Apache Superset).

No **TCC (SIRDA 2.0)**, o salto é sair de um **painel passivo com raios circulares fixos** para um **sistema ativo de apoio à decisão** com 4 evoluções integradas:
1. **Física real de propagação:** trocar raios circulares fixos (5–15 km) por **elipses orientadas pelo vento** (ERA5/INMET) ponderadas pelo tipo de vegetação (MapBiomas).
2. **Motor espacial escalável:** trocar interseções geométricas pesadas em memória (`R-Tree`/`cKDTree`) por **indexação hexagonal Uber H3 (`uint64`)** em arquitetura híbrida (**DuckDB** em lote + **Apache Druid** em *streaming*).
3. **Ação proativa (*push*):** emitir alertas automáticos via **Webhooks (WhatsApp e REST)** com controle de *cooldown* e boletins **SitRep (ICS-209) em PDF**.
4. **Interface conversacional confiável:** criar um assistente via **FastMCP + RAG (`duckdb vss`) + *Code Mode*** para responder perguntas em português com menos erros numéricos do que o mesmo LLM gerando SQL livre.

---

## 2. Dissecação dos 5 Objetivos Específicos

### Objetivo 1 — Pipeline em lote (DuckDB) e simulação de *streaming* (Kafka → Druid)
- **Como será feito:** ingerir focos do INPE (2024–2026), séries horárias de vento/umidade (ERA5/INMET), cobertura do solo (MapBiomas) e histórico de apagões (ONS) validados com **Pydantic**; processar primeiro em lote no **DuckDB** sobre arquivos `GeoParquet` e depois publicar no **Kafka** para o **Apache Druid** simular fluxo contínuo.
- **Resultado esperado:** base unificada e validada sem erro de schema, garantindo reprodutibilidade no lote antes de estressar o *streaming*.

### Objetivo 2 — Indexação Uber H3 e Elipses de Vento
- **Como será feito:** pré-indexar todas as malhas estáticas em células H3 (`uint64`, resoluções 7 e 9) e gerar elipses direcionais nos clusters de fogo usando velocidade/direção do vento e inflamabilidade do solo.
- **Resultado esperado:**
  - **Desempenho:** redução expressiva no tempo das junções espaciais frente ao `R-Tree`/`cKDTree` atual.
  - **Qualidade física:** redução de falsos alarmes (especialmente a barlavento — contra o vento), mantendo ou melhorando a detecção dos desligamentos reais registrados pelo ONS.

### Objetivo 3 — Automação de Alertas via Webhooks (WhatsApp e REST)
- **Como será feito:** despachante assíncrono em Python (OO Shell) com máquina de estados de *cooldown* (ex.: não repetir alerta para o mesmo evento físico dentro de uma janela configurável, a menos que o risco escale).
- **Resultado esperado:** disparo automático sem spam em eventos críticos, tirando do operador a obrigação de ficar olhando o mapa 24h.

### Objetivo 4 — Servidor FastMCP + RAG + *Code Mode* e Boletins PDF (SitRep)
- **Como será feito:** expor ferramentas tipadas no **FastMCP** (encapsulando consultas no Druid/DuckDB e métricas de rede no NetworkX), indexar relatórios do ONS e manuais da Defesa Civil no `duckdb vss` (RAG), adotar **Code Mode** para consultas compostas e gerar boletins padronizados **ICS-209** em PDF.
- **Resultado esperado:** emissão de alertas e relatórios PDF em **menos de 30 segundos**, com números auditáveis vindos direto do banco.

### Objetivo 5 — Avaliação Experimental e *Benchmark* (30 perguntas)
- **Como será feito:** comparar cada módulo contra sua linha de base explícita:
  1. `Uber H3 (DuckDB)` vs. `R-Tree / cKDTree` (tempo de execução).
  2. `Elipses de vento` vs. `Raios fixos 5–15 km` (falsos alarmes e sensibilidade vs. ONS).
  3. `FastMCP + RAG + Code Mode` vs. `mesmo LLM gerando SQL puro` em **30 perguntas operacionais com gabarito (*ground truth*)**.
- **Resultado esperado (Hipóteses $H_1, H_2, H_3$):**
  - **$H_1$ (Acurácia):** FastMCP + RAG vence em *Execution Accuracy* e quase zera erros numéricos/dialeto nas consultas operacionais e físico-topológicas (onde SQL livre erra `LOOKUP` do Druid, FKs Snowflake e fórmulas).
  - **$H_2$ (Eficiência / Hardware Escasso):** menor consumo de tokens e latência por resposta correta, viabilizando inclusive modelos compactos locais (3B–4B na RTX A400 de 4 GB VRAM).
  - **$H_3$ (Fronteira):** em perguntas exploratórias *ad-hoc* fora do catálogo estrito de ferramentas, tools fixas perdem cobertura — é exatamente onde o **Code Mode** entra para recuperar flexibilidade sem abrir mão dos contratos tipados.

---

## 3. Como resumir para a banca em 30 segundos
> *"Na IC construímos a base de dados em tempo real (SIRDA 1.0). No TCC evoluímos em três pilares mensuráveis: física real com elipses de vento, velocidade espacial com Uber H3 em DuckDB + Druid, e inteligência ativa com alertas WhatsApp/PDF e assistente FastMCP + RAG + Code Mode — tudo comparado contra linhas de base objetivas."*
