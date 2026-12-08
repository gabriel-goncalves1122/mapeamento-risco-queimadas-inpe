# Análise Crítica da Literatura (*Text-to-SQL* vs. MCP) e Formulação de Hipóteses (TCC 1)

> **Trilha Acadêmica**: [Portal TCC (`docs/academic/tcc/README.md`)](../README.md) | [Frente 2: FastMCP & RAG](02_agentes_ia_mcp_e_text_to_druidsql.md) | [Evidências Empíricas](06_evidencias_e_dados_para_revisao_bibliografica.md)

Este documento consolida a análise empírica dos trabalhos relacionados apresentados na revisão bibliográfica do TCC 1 — cruzando resultados primários do **arXiv** e do *leaderboard* oficial do **BIRD** com as restrições arquiteturais do **SIRDA 2.0** — e formaliza as hipóteses testáveis para o experimento das **30 perguntas operacionais** no TCC 2.

---

## 1. Síntese Quantitativa da Literatura Consultada

### 1.1 Benchmarks e Pipelines de *Text-to-SQL* Livre

| Trabalho | Métricas / Resultados Verificados (Fontes Primárias) | Modos de Falha e Custo Operacional |
| :--- | :--- | :--- |
| **BIRD** (`arXiv:2305.03111`, `bird-bench.github.io`) | **Humanos:** 72,37% (sem conhecimento externo) e **92,96%** (com conhecimento externo).<br>**GPT-4 original:** 34,88% Test EX (sem conhecimento) / **54,89%** Test EX (com conhecimento).<br>**Leaderboard atual (Top 10 com *Oracle Knowledge*):** 78,70%–83,40% Test EX (~9,6 pp abaixo de humanos). No *LiveSQLBench* sem dicas prontas, Gemini-2.5-Pro cai para 35,67% (28,67% coloquiais). | Auditoria de 500 falhas (Seção 6): **41,6%** *Wrong Schema Linking*, **40,8%** *Misunderstanding Database Content* (invenção de colunas/tabelas e formato errado), **17,6%** *Misunderstanding Knowledge Evidence* + erros de dialeto SQL (ex.: função MySQL em SQLite). |
| **DIN-SQL** (`arXiv:2304.11015`) | **Spider Test:** 85,3% EX (GPT-4).<br>**BIRD Test:** **55,90% EX** (apenas **+1,01 pp** sobre GPT-4 baseline). | Exige 4 módulos sequenciais por pergunta (*schema linking → classificação → geração → autocorreção*): **~60 s/pergunta** e **~US\$ 0,50/pergunta** com GPT-4. *Schema linking* segue como principal fonte residual de erro. |
| **DAIL-SQL** (`arXiv:2308.15363`) | **Spider Test:** 86,2% EX (86,6% com *self-consistency*).<br>**BIRD Test:** **57,41% EX** (+1,51 pp sobre DIN-SQL). | Melhora eficiência de tokens ao enxugar esquemas dos exemplos *few-shot*, mas sofre para incorporar regras de domínio complexas sem ajuste fino e depende da adequação do dialeto. |

### 1.2 Estudos Empíricos Recentes: *Text-to-SQL* vs. Ferramentas Tipadas / MCP (2025–2026)

| Estudo | Cenário Testado | Resultado Principal | Descoberta-Chave para o TCC |
| :--- | :--- | :--- | :--- |
| **Bogliolo (2026)** `arXiv:2608.22063` | 3 arquiteturas MCP em 4 modelos locais (3B–8B), 17 tarefas (Sakila) | **Pack de tools verticalizadas de domínio:** média **0,939** (85% corretas), **5,2 s** e **3.582 tokens**/correta.<br>**SQL livre (`execute_sql`):** média **0,666** (33% corretas), **51,9 s** e **11.858 tokens**/correta.<br>**Pack genérico raso por tabela:** **0,605** (31% corretas) — **pior que SQL livre**. | **1) Armadilha das *thin tools*:** expor tools por tabela obriga o LLM a fazer joins "de cabeça".<br>**2) *Model Demotion*:** `llama3.2:3b` saltou de **0,583 → 0,929** com tools de domínio e reduziu tokens/correta em **~11,6×**. |
| **FinAI — Kim et al. (CIKM 2025)** `arXiv:2510.14162` | Function Calling com templates parametrizados vs. Text-to-SQL em finanças | **100% de conclusão** na suíte com menor latência e menor variância de tokens que Text-to-SQL (que falhou em todos os modelos testados). | Templates tipados eliminam erros de sintaxe e garantem reprodutibilidade numérica em métricas financeiras/críticas. |
| **Rumiantsau & Fokeev (2026)** `arXiv:2604.25149` | 100 perguntas analíticas em banco colunar (**ClickHouse**) | Apenas esquema: **45,5%–50,5%** acurácia.<br>Com camada semântica (4 KB): **67,7%–68,7%** (+17 a +23 pp). | Bancos OLAP colunares ampliam erros de granularidade quando o LLM vê só o DDL físico. |
| **GROUND — Pillai (2026)** `arXiv:2608.26157` | 100 perguntas corporativas (82 SQL + 18 abstenção) | Text-to-SQL direto: **0,000** acurácia estrita (79% alucinação, 78% violação de filtro/RLS, **15% erro de grão/dupla contagem**).<br>**GROUND** (camada semântica + validação): **0,951** acurácia, **0,00** violação de filtro/grão. | Erros silenciosos de dupla contagem e omissão de filtros são os mais perigosos em decisão executiva. |
| **Khoeurn et al. (2026)** `arXiv:2611.41327` | 332 tarefas no Spider 2.0-Lite (SQLite e **BigQuery**) | Lookup semântico-físico somente leitura superou tradutor SQL automático em **8 de 8 configurações**. | Tradução livre em dialetos OLAP específicos tende a degradar a execução líquida frente a contratos explícitos. |

---

## 2. Mapeamento de Riscos e Modos de Falha na Arquitetura do SIRDA 2.0

A arquitetura híbrida do SIRDA 2.0 combina fatores que penalizam severamente o *Text-to-SQL* livre, ao mesmo tempo em que exige desenho cuidadoso do servidor **FastMCP**:

### Por que o *Text-to-SQL* livre tende a falhar no SIRDA 2.0
1. **Esquema Snowflake + Dialeto Apache Druid + Extensão H3 no DuckDB:**
   A tabela fato `fato_eventos_incendio` armazena exclusivamente chaves estrangeiras (`cd_mun`, `fk_hospital`, `fk_terra_indigena`) e métricas numéricas. No Druid, consultas textuais exigem `LOOKUP(CAST(fk AS VARCHAR), 'dim_...')` e agregação prévia por FK para evitar dupla contagem de `total_focos`; no DuckDB, exigem funções específicas da extensão `h3` (`uint64`). Modelos treinados em SQLite/PostgreSQL tendem a gerar `JOIN` incompatível, errar colunas de tempo (`__time`, `TIME_FLOOR`) ou inflar somatórios.
2. **Fórmulas físico-topológicas com travas:**
   Se o LLM gerar $I_{\text{linha}} = I_{\text{pressão}} \cdot \ln(V_{\text{kV}} + 1)$ ou o piso $\max(d_{\text{km}}, 0{,}1)$ manualmente em SQL e omitir uma trava ou constante, pode produzir **falso resultado numérico plausível** sem levantar erro de sintaxe.
3. **Ausência de memória documental:**
   SQL puro não acessa manuais da Defesa Civil nem relatórios históricos do ONS indexados no `duckdb vss` (RAG) para contextualizar um boletim SitRep (ICS-209).

### Onde o FastMCP pode falhar (e cuidados de engenharia)
1. **Teto de expressividade (*Ad-hoc Ceiling*):** consultas exploratórias inéditas fora do catálogo de ferramentas tipadas exigirão abstenção controlada ou composição de múltiplas chamadas, enquanto SQL livre possui maior liberdade sintática.
2. **Erro de roteamento ou parametrização:** a falha migra de sintaxe SQL para escolha incorreta da *tool* ou extração imprecisa de argumentos (janelas temporais relativas, código UF, limiares de centralidade $C_B$).
3. **Risco de *thin tool packs*:** conforme demonstrado em `arXiv:2608.22063`, ferramentas que apenas devolvem linhas brutas deixam agregações para o LLM e reduzem a acurácia. Toda agregação deve ocorrer vetorizada no Python/DuckDB/Druid (padrão FCIS).

---

## 3. Hipóteses Formalizadas para o Experimento (30 Perguntas)

Para validar a pergunta principal com rigor experimental, o conjunto de **30 perguntas operacionais** com gabarito de referência (previsto na Seção 5 do plano de trabalho) deve ser estratificado em três blocos:
- **Grupo A (~12 perguntas):** consultas operacionais diretas (filtros temporais/UF, lookups Snowflake no Druid, contagem H3 sem dupla contagem);
- **Grupo B (~12 perguntas):** análises físico-topológicas + contexto documental RAG ($I_{\text{pressão}}$, $I_{\text{linha}}$, elipses de vento, subestações $C_B \ge 80$, histórico ONS/ICS-209);
- **Grupo C (~6 perguntas):** consultas exploratórias *ad-hoc* combinando atributos fora das assinaturas padrão.

Sob essa estratificação, formulam-se três hipóteses testáveis:

* **$H_1$ (Acurácia e Fidelidade Numérica nos Grupos A e B):**
  Nas consultas operacionais e físico-topológicas com contexto documental, o assistente **FastMCP + RAG** alcançará **maior *Execution Accuracy*** e **taxa próxima de zero de inconsistências numéricas** frente ao mesmo LLM gerando SQL diretamente — cujos erros se concentrarão em incompatibilidade de dialeto (Druid/H3), *schema linking* das FKs e dupla contagem em agregações.
* **$H_2$ (Eficiência Operacional e *Model Demotion* em Hardware Escasso):**
  Por substituir síntese livre de SQL por seleção de função e preenchimento de argumentos Pydantic, o **FastMCP** consumirá **menos tokens e menor latência por resposta correta**, permitindo inclusive que um **modelo compacto local (3B–4B em 4 GB VRAM)** sustente acurácia operacional viável onde o *Text-to-SQL* degrada acentuadamente.
* **$H_3$ (Fronteira de Cobertura no Grupo C — *Trade-off* Determinismo vs. Flexibilidade):**
  Nas perguntas exploratórias fora do catálogo estrito das ferramentas, o **FastMCP** apresentará queda de cobertura (abstenção segura ou encadeamento parcial), enquanto o *Text-to-SQL* manterá maior amplitude sintática, porém com risco elevado de erro silencioso de negócio — delimitando exatamente onde a abordagem complementar **Code Mode** (execução programática tipada em *sandbox*) deve ser investigada no TCC 2.
