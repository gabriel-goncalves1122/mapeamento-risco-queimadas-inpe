# Guia de Estudo e Bagagem para Defesa — TCC 1 (SIRDA 2.0)

Este diretório reúne os cadernos técnicos de apoio para a defesa do Plano de Trabalho de TCC 1. Cada arquivo disseca um eixo do projeto em linguagem direta: **como funciona por baixo dos panos**, **o que os números provam** e **como responder a perguntas da banca**.

## Índice dos Cadernos

| Arquivo | Tema | O que você encontra lá |
| :--- | :--- | :--- |
| [**`01_propostas_objetivos_e_esperado.md`**](01_propostas_objetivos_e_esperado.md) | Propostas, Objetivos e Resultados Esperados | Visão ponta a ponta do SIRDA 2.0, cada um dos 5 objetivos específicos, como implementar e o que esperar (incluindo limites e *trade-offs*). |
| [**`02_uber_h3_e_duckdb_na_pratica.md`**](02_uber_h3_e_duckdb_na_pratica.md) | Uber H3 + DuckDB + Druid na Prática | Se H3 é código ou configuração de banco, como funciona na RAM/disco, por que troca $O(N \log M)$ por $O(1)$ e papel das resoluções 7 e 9. |
| [**`03_elipses_de_vento_e_combustivel.md`**](03_elipses_de_vento_e_combustivel.md) | Elipses de Vento e Combustível | Como a elipse substitui o raio fixo passo a passo (`EPSG:4326` → `EPSG:5880`), efeito do vento (ERA5/INMET) e inflamabilidade (MapBiomas). |
| [**`04_metricas_ons_e_estatistica.md`**](04_metricas_ons_e_estatistica.md) | Métricas do ONS e Estatística | Explicação das fórmulas ($I_{\text{pressão}}$, $I_{\text{linha}}$, $C_B$), números da Rede Básica e o que Pearson, Spearman e $p$-valor realmente provam. |
| [**`05_guia_referencias_bibliograficas.md`**](05_guia_referencias_bibliograficas.md) | Guia Completo das Referências | O que diz cada artigo citado em `referencias.bib` (Endsley, Rothermel, Van Wagner, H3, DuckDB, Druid, Spider, BIRD, DIN/DAIL-SQL, ReAct, Toolformer, MCP) e como conectá-los na fala. |
