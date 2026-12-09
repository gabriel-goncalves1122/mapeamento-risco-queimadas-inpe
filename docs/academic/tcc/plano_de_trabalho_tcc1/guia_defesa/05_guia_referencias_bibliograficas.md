# 05 — Guia Completo das Referências Bibliográficas (`referencias.bib`)

Resumo direto do que **cada referência citada no seu TCC 1** diz, como funciona e **por que ela está no trabalho**.

---

## Bloco 1 — Consciência Situacional e Problema Operacional

- **Endsley (1995) — *Toward a theory of situation awareness in dynamic systems*:**
  - **O que diz:** define Consciência Situacional em 3 níveis: **Nível 1 (Percepção)** — enxergar os dados brutos; **Nível 2 (Compreensão)** — cruzar dados para entender o que está acontecendo; **Nível 3 (Projeção)** — antecipar o impacto futuro antes da crise estourar.
  - **Onde entra no TCC:** é a espinha dorsal teórica. O INPE entrega Nível 1; o SIRDA 1.0 trouxe Nível 2 (cruzamento espacial); o SIRDA 2.0 avança para Nível 3 (elipses de vento + alertas ativos + assistente conversacional).

---

## Bloco 2 — Física da Propagação do Fogo

- **Van Wagner (1969) — *A simple model for predicting fire spread based on wind and slope*:**
  - **O que diz:** propôs um modelo matemático simples mostrando que o vento inclina a frente de chama e transforma o perímetro circular do fogo em uma **elipse alongada** na direção do vento.
- **Rothermel (1972) — *A mathematical model for predicting fire spread in wildland fuels*:**
  - **O que diz:** modelo clássico do serviço florestal dos EUA (USDA) que calcula a taxa de propagação do fogo combinando **velocidade do vento**, **umidade** e **tipo de combustível vegetal** (gramíneas/pastagens secas propagam muito mais rápido que floresta úmida).
- **Onde entram no TCC:** justificam abandonar os raios fixos (5–15 km) e adotar a fórmula da elipse direcional ponderada por vento (ERA5/INMET) e cobertura do solo (MapBiomas).

---

## Bloco 3 — Engenharia de Dados, Espacial e Grafos

- **Yang et al. (2014) — *Druid: a real-time analytical data store* (SIGMOD):**
  - **O que diz:** apresenta o Apache Druid, banco colunar distribuído feito para ingestão contínua (*streaming* via Kafka) e consultas analíticas agregadas em sub-segundos sobre séries temporais.
- **Raasveldt & Mühleisen (2019) — *DuckDB: an Embeddable Analytical Database* (SIGMOD):**
  - **O que diz:** apresenta o DuckDB, um banco analítico colunar embarcado ("o SQLite do OLAP") que processa arquivos `Parquet` localmente de forma vetorizada sem precisar de servidor pesado.
  - **Onde entra no TCC:** forma a **arquitetura híbrida** com o Druid — DuckDB processa lotes pesados (`spatial`, `h3`, `vss` para RAG) em disco/memória controlada, enquanto o Druid serve o *streaming* e os painéis.
- **Brodsky / Uber Engineering (2018) — *H3: Hexagonal hierarchical spatial index*:**
  - **O que diz:** divide o globo terrestre em uma grade hierárquica de hexágonos identificados por inteiros de 64 bits (`uint64`), garantindo vizinhos equidistantes e transformando buscas geográficas em comparações de inteiros em $O(1)$.
- **Hagberg et al. (2008) — *NetworkX*:**
  - **O que diz:** biblioteca Python para modelagem e análise de grafos complexos. Usada no SIRDA para modelar a Rede Básica do SIN (627 subestações, 1.817 linhas) e calcular a *Betweenness Centrality* ($C_B$).

---

## Bloco 4 — *Text-to-SQL*, Agentes com Ferramentas e Protocolo MCP

- **Spider — Yu et al. (EMNLP 2018):**
  - **O que diz:** primeiro grande *benchmark* cross-domain de *Text-to-SQL* (vários esquemas relacionais diferentes) que consolidou a métrica ***Execution Accuracy* (EX)** — comparar se o resultado retornado pelo SQL gerado bate com o resultado do SQL gabarito.
- **BIRD — Li et al. (NeurIPS 2023):**
  - **O que diz:** levou o *Text-to-SQL* para bancos grandes, sujos e com **conhecimento de domínio** (fórmulas e regras de negócio).
  - **Dado-chave:** o GPT-4 caiu para **54,89% EX** mesmo recebendo dicas de domínio (contra **92,96%** de humanos); os maiores erros foram *schema linking* (**41,6%**) e erro sobre conteúdo/esquema (**40,8%**).
- **DIN-SQL — Pourreza & Rafiei (NeurIPS 2023):**
  - **O que diz:** em vez de pedir o SQL de uma vez, divide em 4 etapas encadeadas (*schema linking → classificação/decomposição → geração → autocorreção*).
  - **Dado-chave:** chegou a 85,3% no Spider, mas no BIRD subiu apenas +1 pp (55,90%) levando ~60 s por pergunta — lento para sala de crise.
- **DAIL-SQL — Gao et al. (VLDB 2024):**
  - **O que diz:** otimiza a seleção de exemplos *few-shot* e enxuga o esquema enviado no prompt para melhorar acurácia (86,2% no Spider; 57,41% no BIRD) gastando menos tokens.
  - **Limitação comum (DIN e DAIL):** continuam gerando **SQL livre**, vulnerável a dialetos específicos (como `LOOKUP` do Druid ou extensões `h3` do DuckDB) e erros silenciosos de agregação.
- **ReAct — Yao et al. (ICLR 2023):**
  - **O que diz:** ensina o LLM a alternar passos de raciocínio (*Thought*) com ações externas (*Action* / chamadas de ferramenta) e leitura do resultado (*Observation*), reduzindo alucinações factuais.
- **Toolformer — Schick et al. (NeurIPS 2023):**
  - **O que diz:** mostra que LLMs podem aprender a chamar APIs/calculadoras externas em vez de tentar fazer contas e buscas "de cabeça".
- **Anthropic (2024) — *Model Context Protocol (MCP) Specification*:**
  - **O que diz:** padroniza como um LLM descobre e chama ferramentas externas tipadas (com contratos de entrada/saída) de forma desacoplada do banco de dados.
  - **Onde entra no TCC:** é a base do **FastMCP**, somado ao **RAG** (documentos históricos) e ao **Code Mode** (geração de código tipado em *sandbox*), que será comparado diretamente contra SQL livre nas 30 perguntas.

---

## Bloco 5 — Bases Oficiais e Caso de Validação Real

- **Sampaio & Caetano (2026):** Relatório Final da IC (SIRDA 1.0) — consolida o baseline de 4,05M registros, benchmarks de capacidade no Druid e estatísticas de 2025.
- **INPE BDQueimadas (2025):** fonte primária de focos de calor orbitais (FRP, coordenadas, risco de fogo).
- **ONS Dados Abertos (2026):** histórico de 8.395 interrupções de carga (2007–2026) e topologia da Rede Básica.
- **MapBiomas Fogo (2026):** série histórica de 40 anos (1985–2024) de área queimada por classe de cobertura do solo.
- **G1 Tocantins (set. 2026):** registro jornalístico do incêndio que destruiu 38 casas na Aldeia Canoanã (TI Parque do Araguaia, TO) — caso real que valida o 1º lugar nacional apontado pelo índice de pressão do SIRDA 1.0.
