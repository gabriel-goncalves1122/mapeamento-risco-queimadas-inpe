# 08 — Corpus Normativo e Operacional: Defesa Civil, Manejo Integrado do Fogo e ONS/ANEEL

> **Navegação**: [<- 07 — Análise Crítica](07_analise_literatura_mcp_vs_text2sql_e_hipoteses.md) | [Portal do TCC (`../README.md`)](../README.md) | [Próximo: 09 — Bases de Ventos e Biomas ->](09_fontes_ventos_e_biomas_brasil.md)

Este documento consolida o levantamento completo de normas técnicas, legislações, rotinas operacionais, planos de contingência e relatórios oficiais da **Defesa Civil**, **IBAMA/Prevfogo**, **ICMBio**, **ONS** e **ANEEL** levantados para fundamentar a **Revisão Bibliográfica do TCC (SIRDA 2.0)** e compor o **acervo documental da base vetorial RAG (`DuckDB vss`)**.

---

## 1. Papel Estratégico deste Corpus no SIRDA 2.0

A arquitetura do SIRDA 2.0 combina consulta estruturada via protocolo **FastMCP** sobre o **Apache Druid / DuckDB** com busca semântica (**RAG**) em documentos normativos e operacionais. Esse acervo cumpre três funções simultâneas no projeto:

1. **Fundamentação Acadêmica e Normativa (TCC / TFG)**: Substitui suposições genéricas por critérios oficiais brasileiros (codificação COBRADE, normas de segurança de linhas de transmissão NBR-5422 / Submódulo 2.4, critérios de apuração de perturbações `RO-AO.BR.03` e definição legal de incêndio florestal na Lei nº 14.944/2024).
2. **Padronização de Alertas e Boletins SitRep (Frente 1)**: Alinha os boletins automáticos gerados pelo sistema ao **Sistema de Comando em Operações (SCO / ICS)** da SEDEC e à arquitetura **IDAP / Defesa Civil Alerta**.
3. **Memória Vetorial para o Assistente IA (Frente 2 — RAG)**: Permite que o LLM responda perguntas híbridas (ex.: *"Quais subestações críticas estão próximas a incêndios hoje e qual o procedimento do Submódulo 5.6 e do SCO aplicável?"*) citando cláusulas e códigos oficiais sem alucinação.

---

## 2. Legislação Federal de Referência

### 2.1. Lei nº 12.608, de 10 de abril de 2012 — Política Nacional de Proteção e Defesa Civil (PNPDEC)
* **Órgão emissor**: Presidência da República (Casa Civil)
* **Ano / Atualizações**: 2012 (com atualizações da Lei nº 14.750/2023)
* **URL oficial**: https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2012/lei/l12608.htm
* **Conteúdo técnico e aplicabilidade**:
  * Institui a **PNPDEC**, o Sistema Nacional de Proteção e Defesa Civil (**SINPDEC**) e o Conselho Nacional (**CONPDEC**).
  * Estrutura a gestão de desastres em cinco eixos: **prevenção, mitigação, preparação, resposta e recuperação**, distribuindo competências entre União, Estados e Municípios.
  * Estabelece a obrigatoriedade de **Planos de Contingência** com avaliação e prestação de contas anual (art. 22, § 6º) e integra o monitoramento de riscos ao envio de alertas públicos.
* **Uso no TCC / RAG**: Marco legal obrigatório na seção de Motivação e Revisão Bibliográfica para justificar sistemas de monitoramento contínuo e emissão proativa de alertas (*push*).

### 2.2. Lei nº 14.944, de 31 de julho de 2024 — Política Nacional de Manejo Integrado do Fogo (PNMIF)
* **Órgão emissor**: Presidência da República (Casa Civil)
* **Ano**: 2024
* **URL oficial**: https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2024/lei/l14944.htm
* **Conteúdo técnico e aplicabilidade**:
  * Institui a **PNMIF** e altera o Código Florestal (Lei nº 12.651/2012) e a Lei de Crimes Ambientais (Lei nº 9.605/1998).
  * Define conceitos jurídicos e operacionais essenciais para evitar ambiguidade na classificação de focos de calor:
    * **Incêndio florestal**: fogo não controlado e não planejado em vegetação que exija resposta;
    * **Queima controlada**: uso planejado do fogo para fins agrossilvipastoris mediante autorização;
    * **Queima prescrita**: uso técnico do fogo para conservação ambiental, redução de material combustível e prevenção de grandes incêndios.
* **Uso no TCC / RAG**: Fundamenta por que nem todo foco detectado por satélite tem o mesmo peso operacional e orienta o glossário semântico do assistente MCP/RAG.

---

## 3. SEDEC / CENAD / MIDR — Doutrina, COBRADE, SCO e Alertas Nacionais

*Central oficial de publicações SEDEC*: https://www.gov.br/mdr/pt-br/centrais-de-conteudo/publicacoes/protecao-e-defesa-civil-sedec

### 3.1. Classificação e Codificação Brasileira de Desastres (COBRADE)
* **Órgão emissor**: Secretaria Nacional de Proteção e Defesa Civil (SEDEC) / MIDR
* **Formato / URL direta**: PDF — https://www.gov.br/mdr/pt-br/centrais-de-conteudo/publicacoes/protecao-e-defesa-civil-sedec/DOCU_cobrade2.pdf
* **Detalhamento técnico**:
  * Padroniza a taxonomia oficial de desastres usada no Brasil (S2ID e Defesa Civil Alerta).
  * No **Grupo 1 (Naturais) → Subgrupo 4 (Climatológico) → Tipo 1 (Seca)**, estabelece os códigos diretamente ligados ao domínio do SIRDA:
    * **`1.4.1.3.1` — Incêndio florestal (em áreas protegidas)**: incêndios em parques, APAs e APPs nacionais, estaduais ou municipais (aplicável a Terras Indígenas e Unidades de Conservação).
    * **`1.4.1.3.2` — Incêndio florestal (em áreas não protegidas)**: incêndios em vegetação fora de unidades de proteção, com reflexos na qualidade do ar e infraestrutura.
    * **`1.4.1.1.0` — Estiagem**, **`1.4.1.2.0` — Seca** e **`1.4.1.4.0` — Baixa umidade do ar**: eventos climatológicos precursores de risco extremo.
* **Uso no TCC / RAG**: Permite enriquecer os payloads de alarme (Webhooks / CAP) e os boletins SitRep com o código COBRADE exato conforme a interseção espacial (ex.: foco em Terra Indígena recebe `1.4.1.3.1`).

### 3.2. Gerenciamento de Desastres — Sistema de Comando em Operações (SCO)
* **Órgão emissor**: SEDEC / MIDR
* **Código / URL direta**: `PUBL_capacitacao_009__sco.pdf` — https://www.gov.br/mdr/pt-br/centrais-de-conteudo/publicacoes/protecao-e-defesa-civil-sedec/PUBL_capacitacao_009__sco.pdf
* **Detalhamento técnico**:
  * Manual oficial de capacitação da Defesa Civil brasileira para o **SCO** (adaptação nacional do *Incident Command System* — ICS).
  * Define princípios estruturantes de resposta a emergências: **comando único ou unificado**, **organização modular**, **terminologia comum**, **alcance de controle**, **comunicações integradas** e **Plano de Ação no Incidente (PAI)**.
* **Uso no TCC / RAG**: Fornece o vocabulário e a estrutura oficial para os boletins automáticos SitRep (em vez de usar apenas o modelo norte-americano ICS-209 isoladamente, o TCC referencia o equivalente oficial brasileiro **SCO/SEDEC**).

### 3.3. Módulo de Formação: Elaboração de Plano de Contingência — Livro Base
* **Órgão emissor**: Ministério da Integração Nacional (atual MIDR) / SEDEC
* **Edição / ISBN**: 2017, 1ª Edição, 62 páginas (ISBN 978-85-68813-07-2)
* **URL direta**: https://www.gov.br/mdr/pt-br/centrais-de-conteudo/publicacoes/protecao-e-defesa-civil-sedec/ElaboraodePlanodeContingncia.pdf
* **Detalhamento técnico**:
  * Guia metodológico para estruturação de **Planos de Contingência (PLANCON)** e registro no S2ID.
  * Descreve o ciclo em 5 etapas (*preparar, analisar, desenvolver, implantar e revisar*), a cadeia operacional **Monitoramento → Alerta → Alarme**, a adoção do SCO na resposta e um roteiro de simulados em 9 passos.
  * Identifica expressamente (p. 37) o monitoramento federal de **Incêndios Florestais** pelo **IBAMA e pela Plataforma CIMAN Nacional**.

### 3.4. Plano Nacional de Proteção e Defesa Civil (PNPDC) — Versão 4 e Guias Complementares
* **PNPDC V4 (horizonte 2025–2035)** — SEDEC / MIDR:
  * **URL direta**: https://www.gov.br/mdr/pt-br/centrais-de-conteudo/publicacoes/protecao-e-defesa-civil-sedec/20251110_PNPDC__V4_PGduplacompactado.pdf
  * Documento estratégico nacional com metas, indicadores e diretrizes de governança do SINPDEC.
* **Guia Prático de Utilização de Alertas do Governo Federal**:
  * **URL direta**: https://www.gov.br/mdr/pt-br/centrais-de-conteudo/publicacoes/protecao-e-defesa-civil-sedec/copy_of_guiapraticodesastres.pdf
* **Caderno Técnico GIRD+10 (Gestão Integrada de Riscos e Desastres)**:
  * **URL direta**: https://www.gov.br/mdr/pt-br/centrais-de-conteudo/publicacoes/protecao-e-defesa-civil-sedec/copy_of_Caderno_GIRD10__.pdf

### 3.5. Ecossistema CENAD / IDAP / Defesa Civil Alerta (Cell Broadcast)
* **Órgão emissor**: MIDR / SEDEC / CENAD (em conjunto com Anatel e Ministério das Comunicações)
* **Período**: 2023–2026
* **URLs verificadas**:
  * Página do CENAD: https://www.gov.br/mdr/pt-br/assuntos/protecao-e-defesa-civil/informacoes-uteis/centro-nacional-de-gerenciamento-de-riscos-e-desastres-cenad
  * Interface de Divulgação de Alertas Públicos (IDAP): https://www.gov.br/mdr/pt-br/noticias/conheca-a-interface-de-divulgacao-de-alertas-publicos-idap
  * Portal Defesa Civil Alerta: https://www.gov.br/mdr/pt-br/assuntos/protecao-e-defesa-civil/defesa-civil-alerta
  * Normas de envio de alertas: https://www.gov.br/mdr/pt-br/assuntos/protecao-e-defesa-civil/defesa-civil-alerta/normas
  * Requisitos e Recomendações (Gestão de Riscos): https://www.gov.br/mdr/pt-br/assuntos/protecao-e-defesa-civil/defesa-civil-alerta/gestao-de-riscos
  * FAQ Cell Broadcast: https://www.gov.br/mdr/pt-br/assuntos/protecao-e-defesa-civil/defesa-civil-alerta/alertas-de-emergencia-sem-fio-2013-cellbroadcast
  * Apresentação de lançamento (PDF): https://www.gov.br/mdr/pt-br/assuntos/protecao-e-defesa-civil/defesa-civil-alerta/240807-lancamento-dcalertas.pdf
* **Detalhamento técnico**:
  * Descreve a arquitetura oficial brasileira de disseminação de alertas: **IDAP** (SMS 40199, Telegram, WhatsApp, TV por assinatura e Google Alertas Públicos) + **Defesa Civil Alerta** (*Cell Broadcast* em redes 4G/5G sem necessidade de cadastro prévio).
  * Consolida o arcabouço regulatório (Lei 12.608/2012, **Portaria MIDR nº 2.216**, **Resolução Anatel nº 739/2020**, art. 15-B da **Lei 12.983/2014**) e mostra (slide 9 do PDF) a integração direta do monitoramento de **Incêndios Florestais** via **CIMAN, IBAMA, INPE e ICMBio** na interface IDAP.

---

## 4. IBAMA / Prevfogo, ICMBio e Defesas Civis Estaduais

### 4.1. IBAMA / Prevfogo — Cartilha PNMIF (2026)
* **Título**: *Manejo Integrado do Fogo: a nova política de gestão compartilhada e responsável do fogo no Brasil*
* **Órgão emissor**: IBAMA / Prevfogo (revisão MMA/CGMIF e ICMBio/CEMIF)
* **Ano / ISBN**: 2026, 34 p. (ISBN 978-65-5799-083-4)
* **URLs**:
  * Página Prevfogo: https://www.gov.br/ibama/pt-br/assuntos/fiscalizacao-e-protecao-ambiental/manejo-integrado-do-fogo/prevfogo
  * Publicações MIF: https://www.gov.br/ibama/pt-br/centrais-de-conteudo/publicacoes/manejo-integrado-do-fogo
  * PDF direto: https://www.gov.br/ibama/pt-br/centrais-de-conteudo/publicacoes/arquivos/Revistas/cartilhaPNMIF.pdf
* **Detalhamento técnico**: Explica a operacionalização da Lei nº 14.944/2024 e do Decreto nº 12.173/2024 (**COMIF**, **CIMAN Federal** e Resoluções COMIF nº 1 a nº 5), detalhando os **PMIFs**, o **Sisfogo** (base nacional de dados de incêndios e áreas queimadas) e a ferramenta nacional padronizada de gerenciamento de incidentes (**SCI/ICS**).

### 4.2. IBAMA / Prevfogo — Roteiro Metodológico de Plano Operativo
* **Título**: *Roteiro Metodológico para Elaboração de Plano Operativo de Prevenção e Combate aos Incêndios Florestais*
* **Órgão emissor**: IBAMA / Prevfogo
* **URLs**: Página https://www.gov.br/ibama/pt-br/centrais-de-conteudo/publicacoes/manejo-integrado-do-fogo | PDF direto: https://www.gov.br/ibama/pt-br/centrais-de-conteudo/publicacoes/arquivos/livros/20250428_roteiro_metodologico.pdf
* **Detalhamento técnico**: Define o planejamento sazonal por período de estiagem (dimensionamento de brigadas, aceiros preventivos, logística e estratégias de combate).

### 4.3. ICMBio — Planos de Manejo Integrado do Fogo (PMIFs)
* **Órgão emissor**: Instituto Chico Mendes de Conservação da Biodiversidade (ICMBio)
* **URLs**:
  * Repositório aberto de PMIFs: https://www.gov.br/icmbio/pt-br/centrais-de-conteudo/publicacoes/planos-de-manejo-integrado-do-fogo
  * Exemplo verificado (PDF): https://www.gov.br/icmbio/pt-br/centrais-de-conteudo/publicacoes/planos-de-manejo-integrado-do-fogo/PMIF_REBIO_Uniao_2022_VF.pdf
* **Detalhamento técnico**: Reúne PMIFs aprovados para Unidades de Conservação federais com diagnóstico do regime de fogo, zoneamento de risco e ações de resposta.

### 4.4. Defesas Civis Estaduais (CEDEC-MG e CEPDEC-SP / SEMIL-SP)
1. **Plano Estadual de Enfrentamento aos Incêndios Florestais 2026–2031 (CEDEC-MG)**:
   * **URL (PDF direto)**: https://www.mg.gov.br/system/files/media/defesacivil/documento_detalhado/2026/plano-estadual-de-enfrentamento-aos-incendios-florestais-2026-2031.pdf
   * Planejamento estratégico e operacional de MG para prevenção e resposta a incêndios florestais no ciclo 2026–2031.
2. **Resoluções Plano de Contingência Estiagem | São Paulo Sem Fogo 2026 (CEPDEC-SP)**:
   * **URL**: https://www.defesacivil.sp.gov.br/sec_defesa_civil/res_pcpdc_estiagem_2026
   * Resoluções CMIL nº 009/610/26 a nº 024/610/26 que implementam regionalmente os Planos de Contingência na RMSP e nas regiões I-1 a I-15.
3. **Roteiro de Apoio para Implantação e Revisão do PPCIF (SEMIL-SP / Operação Corta-Fogo, 2021, v2)**:
   * **URL página**: https://sigam.ambiente.sp.gov.br/sigam3/Default.aspx?idPagina=16894
   * **URL PDF direto**: https://sigam.ambiente.sp.gov.br/sigam3/Repositorio/519/Documentos/RPPN/Roteiro_Apoio_PPCIF_Vs_2_13-04-2021.pdf
   * **Destaque importante**: Cita expressamente **linhas de transmissão de energia elétrica** como fator de risco antrópico/infraestrutural obrigatório no diagnóstico e mapa operativo (p. 2 e legenda da p. 9), integrando focos de satélite.

---

## 5. ONS e ANEEL — Procedimentos de Rede, Rotinas Operacionais e Queimadas

*Portal oficial do Manual de Procedimentos da Operação (MPO)*: https://www.ons.org.br/paginas/sobre-o-ons/procedimentos-de-rede/mpo

### 5.1. Rotina Operacional `RO-AO.BR.03` — Consistência dos Dados de Perturbações
* **Localização normativa**: MPO — Módulo 5 — Submódulo 5.13 — Item 4.3.2
* **Código / Revisão / Vigência**: `RO-AO.BR.03` | Revisão **09** | Vigência **28/01/2026** (11 p.)
* **URL (PDF direto)**: https://www.ons.org.br/MPO/Documento%20Normativo/4.%20Rotinas%20Operacionais%20-%20SM%205.13/4.3.%20Rotinas%20P%C3%B3s-Opera%C3%A7%C3%A3o/4.3.2.%20Apura%C3%A7%C3%A3o%20de%20Dados/RO-AO.BR.03_Rev.09.pdf
* **Detalhamento técnico**:
  * Norma que rege a consistência e validação das perturbações e desligamentos forçados no SIN (Rede de Operação e Distribuição com corte ≥ 100 MW por ≥ 10 min) no sistema **SIPER** e armazenamento na **BDT**.
  * Exige registro detalhado de: tipo de desligamento, origem, **causa** (ex.: queimadas), tipo de defeito, fases envolvidas, localização da falta, atuação de relés/proteções, SEP, desempenho do religamento automático (item 6.2.1), carga interrompida (MW/MWh) e municípios afetados (item 5.2.2 e Anexo 1).
* **Uso no TCC / RAG**: É a norma exata por trás do dataset `INTERRUPCAO_CARGA` da AWS S3 do ONS usado no *backtesting* do SIRDA 2.0.

### 5.2. Procedimentos de Rede Relacionados à Transmissão, Contingência e Perturbações
| Código | Título | Revisão / Vigência | URL Direta (PDF) | Relevância para Queimadas & SIRDA 2.0 |
| :--- | :--- | :--- | :--- | :--- |
| **Submódulo 2.4** | Requisitos Mínimos para Linhas de Transmissão | Rev. 2 (Res. ANEEL nº 791/02, 24/12/2002) | [PDF](https://www.ons.org.br/ProcedimentosDeRede/M%C3%B3dulo%202/Subm%C3%B3dulo%202.4/Subm%C3%B3dulo%202.4_Rev_0.2.pdf) | Inclui a **faixa de servidão** no conceito da LT (item 3.2.3), define critérios térmicos/ampacidade (brisa ≤ 1 m/s, limite de 90 °C nos condutores, itens 6.1.3–6.1.5) e distâncias NBR-5422. |
| **Submódulo 2.7** | Requisitos de telessupervisão para a operação | Rev. 2.0 (Res. ANEEL nº 461/11, 11/11/2011) | [PDF](https://www.ons.org.br/ProcedimentosDeRede/M%C3%B3dulo%202/Subm%C3%B3dulo%202.7/Subm%C3%B3dulo%202.7_Rev_2.0.pdf) | Especifica SCADA/SOE (GPS ≤ 1 ms) e exige cadastro de **latitude e longitude de todas as instalações e torres de LTs** (item 13.3.5(c)). |
| **Submódulo 5.6** | Operação em contingência | Rev. 2020.12 (REN ANEEL nº 903/2020, 01/01/2021) | [PDF](https://proxyportais.ons.org.br/ons.portalempregado.proxy/garapi/api/processo/retornarpdf?url=/sites/soumaisons/portalgar/ecmpdf/Subm%C3%B3dulo%205.6-OP_2020.12.pdf) | Rege operação sob indisponibilidade não programada de LTs; obriga o ONS a considerar **restrições temporárias** informadas em tempo real pelos agentes (item 1.7.1) e manobras preventivas. |
| **Submódulo 6.2** | Análise da operação, ocorrências e perturbações | Rev. 2021.06 (Desp. ANEEL nº 1.895/2021, 02/07/2021) | [PDF](https://proxyportais.ons.org.br/ons.portalempregado.proxy/garapi/api/processo/retornarpdf?url=/sites/soumaisons/portalgar/ecmpdf/Subm%C3%B3dulo%206.2-OP_2021.06.pdf) | Normatiza triagem de ocorrências, abertura de RO/RAO/RAP (reincidências ou Severidade SM ≥ 1) e estatísticas por causa. |
| **Submódulo 6.3** | Elaboração do Relatório de Análise de Perturbação (RAP) | Rev. 2021.06 (Desp. ANEEL nº 1.895/2021, 02/07/2021) | [PDF](https://proxyportais.ons.org.br/ons.portalempregado.proxy/garapi/api/processo/retornarpdf?url=/sites/soumaisons/portalgar/ecmpdf/Subm%C3%B3dulo%206.3-PR_2021.06.pdf) | Define o fluxo de investigação conjunta e a estrutura oficial do **RAP** (Anexo A): situação pré-distúrbio, sequência cronológica, proteções, corte de carga (MW/MWh) e providências. *(Histórico: [Submódulo 22.3 Rev. 0.1](https://www.ons.org.br/ProcedimentosDeRede/M%C3%B3dulo%2022/Subm%C3%B3dulo%2022.3/Subm%C3%B3dulo%2022.3_Rev_0.1.pdf))*. |

### 5.3. Evidências Operacionais, IPIE/RAP Públicos e Campanha ANEEL 2026
1. **Nota Oficial ONS (12/09/2017): "Queimadas espontâneas próximas as linhas de transmissão afetam a operação do sistema elétrico"**:
   * **URL**: https://www.ons.org.br/Paginas/Noticias/20170912-queimadas_linhastransmissao.aspx
   * **Destaques**: Documenta 21 desligamentos de LTs em um único domingo (incluindo LTs 500 kV Imperatriz–Presidente Dutra C1/C2 e Tucuruí–Marabá), explica a fiscalização da ANEEL nas **faixas de servidão** e descreve a medida operativa preventiva do ONS: **redução de carregamento nas LTs** para ampliar a margem de segurança elétrica.
2. **Painéis de Qualidade do Suprimento — Indicadores de Desempenho do SIN (ONS)**:
   * **URL**: https://www.ons.org.br/Paginas/resultados-da-operacao/qualidade-do-suprimento-paineis.aspx
   * **Destaques**: Formaliza a sazonalidade oficial de causas: **queimadas** concentram maior participação nas perturbações da Rede Básica no **3º trimestre e início do 4º trimestre** (final da estação seca).
3. **Exemplos Reais de Documentos IPIE e RAP (Ocorrência Sistêmica 15/08/2023)**:
   * **IPIE `ONS – 021/2023` (v3, 17/08/2023)**: [PDF direto](https://www.ons.org.br/AcervoDigitalDocumentosEPublicacoes/ONS-IPIE_021_2023%2015_Ago_08h31min_Ocorr%C3%AAncia%20Sist%C3%AAmica_Abertura%20de%20Interliga%C3%A7%C3%B5es_v3.pdf) — Na p. 1 traz explicitamente a checagem de *"ocorrência de queimadas nem de tempo severo no momento da perturbação"* como variável padrão de triagem.
   * **RAP `2023.08.15` (versão final)**: [Página](https://www.ons.org.br/Paginas/Noticias/20231009_ONS_publica_nova_versao_do_Relatorio_de_Analise_de_Perturbacao_RAP_sobre_a_ocorrencia_de_15_de_agosto.aspx) | [PDF direto](https://www.ons.org.br/AcervoDigitalDocumentosEPublicacoes/RAP%202023.08.15%2008h030min%20vers%c3%a3o%20final.pdf).
4. **Campanha ANEEL 2026: "Prevenção de Incêndios próximos à Linhas de Transmissão de Energia (2026)"**:
   * **Órgão / Data**: ANEEL (30/06/2026)
   * **URL**: https://www.gov.br/aneel/pt-br/assuntos/campanhas/prevencao-de-incendios-proximos-a-linhas-de-transmissao-de-energia-2026
   * **Destaques**: Apresenta o **Sistema de Gestão Geoespacializada da Transmissão (GGT)**, aplicativo de registro fotográfico de limpeza de faixas de servidão pelas transmissoras e o **Painel de Monitoramento** de desligamentos forçados provocados por queimadas.

---

## 6. Recomendações de Download para o Corpus RAG (`DuckDB vss`)

Para o experimento do **TCC (SIRDA 2.0)**, recomenda-se ingerir inicialmente um subconjunto enxuto e de alta densidade semântica (10 documentos):
1. `DOCU_cobrade2.pdf` (SEDEC — códigos COBRADE)
2. `PUBL_capacitacao_009__sco.pdf` (SEDEC — protocolo SCO)
3. `ElaboraodePlanodeContingncia.pdf` (SEDEC — ciclo PLANCON e alerta/alarme)
4. `20251110_PNPDC__V4_PGduplacompactado.pdf` (SEDEC — PNPDC 2025–2035)
5. `cartilhaPNMIF.pdf` (IBAMA/Prevfogo — Lei 14.944/2024 e Sisfogo)
6. `RO-AO.BR.03_Rev.09.pdf` (ONS — consistência de perturbações)
7. `Submódulo 2.4_Rev_0.2.pdf` (ONS — faixas de servidão e critérios térmicos)
8. `Submódulo 5.6-OP_2020.12.pdf` (ONS — operação em contingência)
9. `Submódulo 6.2-OP_2021.06.pdf` e `Submódulo 6.3-PR_2021.06.pdf` (ONS — triagem e estrutura do RAP)
10. `Roteiro_Apoio_PPCIF_Vs_2_13-04-2021.pdf` (SEMIL-SP — plano de prevenção com LTs mapeadas)
