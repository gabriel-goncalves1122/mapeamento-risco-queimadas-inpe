# 02 — Uber H3 e DuckDB na Prática (Código, Banco e Memória RAM)

Este guia responde diretamente às três dúvidas mais comuns de arquitetura: **H3 é código ou configuração de banco? Ele joga os pontos na RAM? Como fica mais rápido que `R-Tree`?**

---

## 1. O Uber H3 é código ou configuração no banco de dados?
**Ele é código (função matemática) + uma coluna comum de número inteiro (`uint64`) gravada nas tabelas.** Não é um "plugin mágico de índice interno" que você liga no Druid.

Funciona assim nos três lugares da nossa stack:
1. **No Python (Camada Silver / Gold):** você usa a biblioteca **`h3-py`** (`h3.latlng_to_cell(lat, lon, res)` e `h3.geo_to_cells(poligono, res)`). Ela transforma coordenadas e polígonos em números inteiros de 64 bits (ex.: `617700169958293503`).
2. **No DuckDB (Processamento em Lote):** o DuckDB tem a extensão oficial **`h3`** (instalada com `INSTALL h3 FROM community; LOAD h3;`). Você pode chamar `h3_latlng_to_cell(lat, lon, 7)` direto dentro de uma query SQL sobre arquivos `.parquet` — sem precisar carregar os dados em objetos Python!
3. **No Apache Druid (Streaming e Superset):** o Druid **não precisa saber o que é geometria nem H3**. Ele recebe o `h3_index_r7` e `h3_index_r9` como **colunas normais** (inteiro/string) no payload Kafka, igual a qualquer `cd_mun` ou `fk_hospital`, e o Superset (`deck.gl H3HexagonLayer`) já desenha os hexágonos direto no mapa a partir desse código.

---

## 2. Ele joga os pontos na RAM para fazer as contas?
**Não da forma pesada que o `GeoPandas / R-Tree` faz hoje!** Veja a diferença concreta:

### Como o SIRDA 1.0 faz hoje (`R-Tree` / `cKDTree` em memória)
1. Carrega todos os polígonos e linhas completas (`Shapely` GeoJSON/Shapefile) na **RAM do Python** (centenas de milhares de vértices).
2. Para cada foco de calor (3,33 milhões), busca na árvore espacial (`STRtree`) quais polígonos estão perto ($O(\log M)$) e depois executa matemática geométrica cara (`polygon.contains(point)` ou `line.distance(point)`) vértice por vértice.
3. Complexidade total: **$O(N \log M)$** + alto custo de CPU e RAM com geometrias complexas.

### Como o SIRDA 2.0 faz com Uber H3 + DuckDB
1. **Pré-processamento estático (Camada Silver — feito 1 vez):**
   - Cada Terra Indígena, Hospital (com buffer) ou Linha de Transmissão é "carimbada" (*polyfill*) na grade hexagonal H3.
   - O resultado salvo em `GeoParquet` é uma tabela magra com apenas duas colunas: `(h3_cell_uint64, fk_infraestrutura)`.
   - Não há mais polígonos gigantes na memória na hora da consulta!
2. **Conversão do foco de calor (Tempo de execução):**
   - Cada foco `(lat, lon)` passa por uma fórmula matemática pura em **$O(1)$** que devolve um único inteiro `uint64`: o ID do hexágono onde ele caiu.
3. **O "cruzamento espacial" vira um `JOIN` comum de inteiros:**
   ```sql
   SELECT f.id_evento, d.fk_linha_transmissao
   FROM focos_h3 f
   INNER JOIN dim_linhas_h3 d
     ON f.h3_r9 = d.h3_r9;
   ```
   - Isso é um **Hash Join de inteiros de 64 bits** em **$O(1)$ amortizado**!
   - **E quanto à RAM?** O DuckDB executa vetorizado em blocos (colunas) e suporta processamento ***out-of-core***: se você configurar `SET memory_limit='1GB';`, ele faz *spill* controlado para disco temporário sem nunca estourar a RAM ou dar OOM, mesmo em máquina escassa!

---

## 3. Por que usamos duas resoluções (Res. 7 e Res. 9)?
O H3 é **hierárquico** (cada hexágono "pai" contém aproximadamente 7 hexágonos "filhos"):
- **Resolução 7 (~5,16 km² por hexágono, aresta ~1,22 km):** ideal para **grandes polígonos** (Terras Indígenas, municípios, agregação nacional no mapa do Superset e cobertura MapBiomas), gerando poucos registros por polígono.
- **Resolução 9 (~0,10 km² por hexágono, aresta ~174 m):** ideal para **infraestruturas estreitas e pontuais** (faixas de servidão de **Linhas de Transmissão**, **Subestações** e **Hospitais**), onde 5 km² seria grosso demais para saber se o fogo está realmente junto à torre ou rodovia.

> **Detalhe técnico para brilhar na banca:** Por que **hexágonos** e não quadrados? Num grid quadrado, um vizinho na diagonal fica mais longe ($\sqrt{2} \approx 1{,}41\times$) do que um vizinho lateral. Num grid hexagonal, **todos os 6 vizinhos estão à exata mesma distância do centro** — o que torna a aproximação de propagação radial/elíptica do fogo muito mais fiel!
