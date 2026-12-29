# ADR 008 — Estratégia Híbrida de Ventos (NASA POWER + INMET) e Conversão Física *Downwind*

- **Status:** Aprovado
- **Data:** 2026-12-15

---

## 1. Contexto e Problema

A evolução do **SIRDA 1.0 → 2.0 (TCC)** substitui buffers circulares isotrópicos por **elipses anisotrópicas orientadas pelo vento**. Na avaliação empírica das fontes meteorológicas abertas:
- A API REST de séries temporais do **INMET** passou a exigir token; porém os **pacotes históricos anuais (ZIP/CSV)** em `portal.inmet.gov.br/uploads/dadoshistoricos/` e o catálogo `/estacoes/T` seguem abertos e sem CAPTCHA.
- A análise espacial entre as **664 estações INMET** e 200 mil focos de queimadas (`cKDTree`) mostrou distância média de **`73,8 km`** (`p50 = 55,8 km`, `p90 = 159,0 km`, **`máx = 465,6 km`**), com **22,4% dos focos a mais de 100 km** da estação mais próxima.
- O **Projeto SONDA/INPE** atualmente não disponibiliza variáveis eólicas para download (apenas solarimétricas).

---

## 2. Decisão

1. **Adoção de arquitetura híbrida com dois extratores independentes na Bronze (`src/ingestao/extratores/`):**
   - **`NasaPowerVentosExtractor`** (fonte primária contínua, sem token): consulta `WS10M`, `WD10M`, `RH2M` e `T2M` na grade oficial $0{,}5^\circ \times 0{,}625^\circ$, derivando automaticamente as células únicas de maior concentração de focos de `fato_inpe_focos.parquet` via Polars *lazy*.
   - **`InmetVentosExtractor`** (validação *ground truth* e rajadas reais, sem token): baixa o catálogo `/estacoes/T` e os pacotes anuais 2024–2026 com `User-Agent` explícito, streaming atômico e retentativas com backoff.
2. **Padronização na Camada Prata (`data/prata/clima/`):**
   - Normalização de acentos (`NFKD`) no matching de cabeçalhos CSV do INMET (resolvendo `DIREÇÃO` vs. `DIRECAO`, elevando validade de direção de `0,0%` para **`97,9%`**).
   - Conversão meteorológica obrigatória em ambas as fontes: `vento_velocidade_kmh = vento_velocidade_ms * 3.6` e `vento_direcao_propagacao_graus = (vento_direcao_origem_graus + 180.0) % 360.0` (*from* → *downwind*).

---

## 3. Consequências

- **Ganhos:**
  - **NASA POWER** entrega **100,0% de preenchimento** em direção do vento e umidade (`6,98 MB` para 20 pontos de grade, 2024-01-01 a 2026-12-12).
  - **INMET** preserva medições reais de superfície e rajadas (picos de até `94,32 km/h` vs. `41,33 km/h` na média horária de grade da NASA POWER) em **627 estações ativas** (`10.081.633` registros).
- **Trade-offs:**
  - A resolução espacial da NASA POWER (~55 km) suaviza extremos locais; por isso o cruzamento estatístico contra o INMET (*Bias*, MAE, RMSE e erro angular) permanece como etapa de validação científica no TCC.
