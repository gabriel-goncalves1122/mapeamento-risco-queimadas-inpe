# 04 — Métricas do ONS, Resultados da IC e o Papel da Estatística

Este guia explica **o que cada fórmula significa**, **quais resultados saíram do cruzamento com o ONS** e **o que fazem Pearson ($r$), Spearman ($\rho$) e o $p$-valor** na tabela de validação.

---

## 1. As 3 Métricas Criadas no SIRDA (O que elas explicam?)

1. **Índice de Pressão Territorial e de Saúde ($I_{\text{pressão}}$):**
   $$I_{\text{pressão}} = \frac{\text{FRP} \cdot (1 + \text{risco})}{\max(d_{\text{km}}, 0{,}1)}$$
   - **FRP (*Fire Radiative Power*, em MW):** mede a potência térmica liberada pelo fogo (fogo mais intenso = número maior).
   - **$(1 + \text{risco})$:** pondera pelo risco climático do INPE (seca/umidade).
   - **$\max(d_{\text{km}}, 0{,}1)$ no denominador:** quanto mais perto o fogo está da Terra Indígena ou hospital, maior a pressão; o piso de `0,1 km` (100 m) evita divisão por zero quando o fogo está *dentro* da área.

2. **Índice de Ameaça às Linhas de Transmissão ($I_{\text{linha}}$):**
   $$I_{\text{linha}} = I_{\text{pressão}} \cdot \ln(V_{\text{kV}} + 1)$$
   - Multiplica a pressão do fogo pelo **logaritmo da tensão da linha** ($V_{\text{kV}}$).
   - **Por que usar $\ln$?** Para dar mais peso a uma linha troncal de **500 kV** do que a uma de **230 kV** (pois uma queda em 500 kV derruba muito mais carga), sem deixar a escala explodir desproporcionalmente.

3. **Centralidade de Intermediação ($C_B$) e Subestações em Risco Extremo ($N_{\text{extremo}}$):**
   - Modelamos a **Rede Básica do SIN ($\ge 230$ kV)** como um grafo no **NetworkX**: **627 subestações** (nós) ligadas por **1.817 linhas de transmissão** (arestas).
   - ***Betweenness Centrality* ($C_B \in [0, 100]$):** mede quantas rotas mínimas de escoamento de energia passam obrigatoriamente por aquela subestação.
   - **Risco Extremo ($C_B \ge 80$):** nós gargalo cuja perda força a energia a fazer desvios longos, podendo disparar o **ERAC** (Esquema Regional de Alívio de Carga) e causar blecautes em cascata.
   - **Resultado concreto:** apenas **6 das 627 subestações** ficaram com $C_B \ge 80$: **R. Verde Norte** ($100{,}00$), **Assis** ($98{,}21$), **Trindade** ($91{,}33$), **Samambaia** ($89{,}30$), **Xavantes** ($89{,}22$) e **Bandeirantes** ($87{,}68$).

---

## 2. O que os Dados Reais do ONS (2007–2026) Mostram?
- **8.395 interrupções forçadas de carga** (critério ONS $\ge 100$ MW por $\ge 10$ min), somando **717,4 GW cortados** e tempo médio de recomposição de **58,7 minutos**.
- **83,64% de toda a carga cortada no país (600,0 GW)** acontece justamente na **Rede Básica ($\ge 230$ kV)** — provando que focar o grafo na Rede Básica cobre o coração do problema.
- **Dois regimes no trimestre seco:**
  - **Agosto:** pico de intensidade térmica perto das linhas ($\sum I_{\text{linha}} = 126{,}17 \times 10^6$) e maior **severidade média por queda** no ONS (**110,4 MW/queda**).
  - **Outubro:** pico de **volume de incêndios** a $\le 15$ km da rede (**8.035 eventos**) e recorde histórico de **quantidade de desligamentos** no ONS (**982 quedas** e **93.751,7 MW** cortados).

---

## 3. O que a Estatística Faz? (Pearson, Spearman e $p$-valor sem mistério)

A pergunta científica que a estatística responde é: **"Essas fórmulas que você inventou ($I_{\text{linha}}$, $C_B$, $N_{\text{extremo}}$) realmente acompanham os apagões reais do ONS, ou são apenas números bonitos sem relação com a realidade?"**

Para provar isso, cruzamos nossos índices com os registros oficiais do ONS usando **três medidas**:

1. **Correlação de Pearson ($r \in [-1, +1]$):**
   - Mede se existe uma **relação linear direta**: quando o nosso índice sobe, o corte de energia no ONS sobe proporcionalmente?
   - `+1` = subida perfeitamente proporcional; `0` = nenhuma relação linear; `-1` = relação inversa.
2. **Correlação de Spearman ($\rho \in [-1, +1]$):**
   - Olha apenas para o **ranking (ordem)**, não para o valor exato. Responde: *"Os meses ou estados que ficam em 1º, 2º, 3º lugar no nosso índice também ficam no topo das quedas do ONS?"* É menos sensível a valores extremos (*outliers*).
3. **$p$-valor (limiar $p < 0{,}05$):**
   - Mede a **probabilidade de o resultado observado ter acontecido por puro acaso**.
   - Se $p = 0{,}011$, há apenas **1,1% de chance** de aquela correlação ser coincidência → dizemos que é **estatisticamente significativa** (abaixo de 5%).

### Leitura Direta da Tabela de Validação (Seção 6 do TCC 1)

| Cruzamento (SIRDA vs. ONS) | Pearson ($r$) | $p$-valor | Spearman ($\rho$) | $p$-valor | O que isso prova para a banca |
| :--- | :---: | :---: | :---: | :---: | :--- |
| $I_{\text{linha}}$ vs. Severidade por queda (MW/ev) | **+0,600** | **0,039** | +0,378 | 0,226 | Fogo mais intenso perto de linhas de maior tensão acompanha linearmente quedas mais severas (significativo no Pearson). |
| Incêndios $\le 15$ km vs. Carga cortada (MW) | **+0,607** | **0,036** | +0,413 | 0,183 | Mais incêndios próximos às linhas coincidem linearmente com mais MW cortados no país. |
| Potência instalada (MW) vs. Carga cortada por UF | **+0,679** | **< 0,001** | **+0,616** | **0,001** | Correlação forte e significativa tanto em valor quanto em ranking por estado. |
| Centralidade ($\sum C_B$) vs. Carga cortada por UF | **+0,483** | **0,011** | **+0,405** | **0,036** | **Achado forte:** estados com nós mais centrais no grafo (topologia) sofrem mais carga cortada — tanto linearmente quanto no ranking! |
| $N_{\text{extremo}}$ vs. Total de quedas ONS | **+0,468** | **0,014** | +0,332 | 0,090 | Estados com mais subestações em risco extremo ($C_B \ge 80$) registram mais eventos de queda. |

> **Se a banca perguntar por que o Spearman não deu significativo ($p > 0{,}05$) nas duas primeiras linhas:**
> As duas primeiras linhas comparam a série **mensal** (apenas $n = 12$ meses), que tem baixo poder estatístico para testes de posto e mistura dois regimes distintos (Agosto com picos de intensidade média e Outubro com pico de volume). Mesmo assim, o coeficiente linear de Pearson ($r \approx +0{,}60$) já deu significativo ($p < 0{,}04$).
