# 03 — Como Funciona a Elipse de Vento e Combustível

## 1. Qual é o problema do modelo atual (SIRDA 1.0)?
Hoje, o sistema traça **raios circulares fixos** (5 km a 15 km) ao redor de cada foco/evento de incêndio. Isso assume propagação **isotrópica** (igual para todos os lados).

Na prática, os dados climáticos que levantamos da reanálise **ERA5 (2024)** mostram que, em crises reais (Araguaia/Bananal, Pantanal/Corumbá e Corredor Sudeste/SP), o vento atingiu **rajadas entre 41,4 e 74,5 km/h** com **umidade relativa de 13% a 20%**. Nessas condições, um círculo erra dos dois lados:
- **Falso alarme a barlavento (contra o vento):** alerta um hospital ou linha de transmissão que está *atrás* do fogo, para onde o vento está empurrando as chamas *para longe*.
- **Subestimação a sotavento (a favor do vento):** uma linha de transmissão a 12 km na direção exata do vento sofre risco real de faíscas e fumaça densa (*flashover*), mesmo fora de um raio fixo de 5–10 km.

---

## 2. Como a elipse funciona matematicamente (Passo a Passo)
A base física vem de **Van Wagner (1969)** e **Rothermel (1972)**: a velocidade do vento ($\|\vec{W}\|$) inclina a chama e a coluna de calor para a frente, pré-aquecendo a vegetação seca a sotavento e alongando o perímetro do fogo em formato elíptico.

No código Python (função pura do **Functional Core**, seguindo o padrão FCIS):

1. **Entrada do evento:** coordenada do foco/cluster `(lat, lon)` em `EPSG:4326`, vetor de vento `(u, v)` do ERA5/INMET (convertido em velocidade $\|\vec{W}\|$ em km/h e ângulo/azimute $\theta$) e classe de uso do solo do **MapBiomas** (ex.: pastagem, savana, floresta).
2. **Projeção métrica temporária (`EPSG:4326` → `EPSG:5880`):**
   - Não se desenha elipse em graus (latitude/longitude distorcem no Brasil). Projetamos o ponto para metros usando `SIRGAS 2000 / Brazil Polyconic (EPSG:5880)`.
3. **Cálculo dos semieixos da elipse:**
   - **Raio basal ($R_0$):** ajustado pelo fator de inflamabilidade da vegetação (MapBiomas: 89,3% da área queimada no Cerrado está em pastagem 38,2% e savana 51,1% — combustíveis finos de secagem rápida têm fator maior que floresta densa).
   - **Semieixo maior ($a$, na direção do vento):**
     $$a = R_0 \cdot [1 + 0{,}25 \cdot \|\vec{W}\|]$$
     *(Se o vento está calmo, $\|\vec{W}\| \approx 0$, então $a \approx R_0$ e a elipse volta a ser um círculo!)*
   - **Semieixo menor ($b$, perpendicular ao vento):** cresce bem menos que $a$ (mantendo-se próximo de $R_0$), criando o formato alongado.
4. **Deslocamento a sotavento e rotação:**
   - O foco de ignição **não fica no centro geométrico da elipse** — ele fica deslocado para trás (próximo ao foco traseiro da elipse), porque o fogo avança muito mais *a favor* do vento do que *contra* ele.
   - Rotaciona-se a elipse pelo ângulo $\theta$ da direção para onde o vento sopra.
5. **Conversão para H3 / saída:**
   - Reprojeta-se o polígono da elipse de volta para `EPSG:4326` e aplica-se `h3.geo_to_cells(elipse, res=9)` para obter a lista de células hexagonais ameaçadas — que então faz o `JOIN` $O(1)$ com as linhas de transmissão, subestações e hospitais!

---

## 3. Como vamos provar que a elipse é melhor que o círculo?
Usaremos o histórico real de **desligamentos forçados do ONS**:
- **Linha de base:** raios circulares fixos (5 km a 15 km).
- **Teste:** quantos alertas disparados pelo círculo **não** coincidiram com desligamentos reais (falsos positivos, sobretudo a barlavento) vs. quantos alertas a elipse eliminou **sem perder** a detecção dos desligamentos reais (sensibilidade/recall).
