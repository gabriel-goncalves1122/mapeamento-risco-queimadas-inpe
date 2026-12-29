# 09 — Catálogo Verificado de Bases de Ventos e Biomas do Brasil

> **Navegação**: [<- 08 — Corpus Normativo Defesa Civil e ONS](08_corpus_normativo_defesa_civil_e_ons.md) | [Portal do TCC (`../README.md`)](../README.md)

Este documento registra a pesquisa técnica verificada diretamente nos portais oficiais para duas lacunas identificadas no **SIRDA 2.0**:
1. **Bases oficiais de Biomas do Brasil** (para estratificação territorial das análises e dimensões Silver/Gold);
2. **Bases meteorológicas de Ventos** (velocidade e direção a 10 m, essenciais para o cálculo das **elipses anisotrópicas** de propagação do fogo).

---

## 1. Bases de Biomas do Brasil

### 1.1. IBGE — Biomas e Sistema Costeiro-Marinho do Brasil (1:250.000)
* **Instituição**: Instituto Brasileiro de Geografia e Estatística (IBGE)
* **Resolução espacial**: Escala **1:250.000** (há também edição legada 1:5.000.000)
* **Edições e cobertura observadas**:
  * **Edição 2025** (`2025_Biomas-e-Sistema-Costeiro-Marinho-do-Brasil-1-250000_shp.zip`, modificado em 18/11/2025, 13 MB)
  * **Edição 2019** (`Biomas_250mil.zip`, 30/10/2019, 14 MB)
  * **Edição 1:5.000.000** (`Biomas_5000mil.zip`, 06/08/2018, 454 KB)
  * Documentos auxiliares e listas municipais por bioma (2018–2024) em `/documentos/`
* **Formato e autenticação**: Shapefile (`.shp` em `.zip`) e PDFs; **download HTTP público direto, sem autenticação/token**.
* **URLs verificadas**:
  * Diretório de vetores: https://geoftp.ibge.gov.br/informacoes_ambientais/estudos_ambientais/biomas/vetores/
  * Download 2025 (1:250.000): https://geoftp.ibge.gov.br/informacoes_ambientais/estudos_ambientais/biomas/vetores/2025_Biomas-e-Sistema-Costeiro-Marinho-do-Brasil-1-250000_shp.zip
  * Download 2019 (1:250.000): https://geoftp.ibge.gov.br/informacoes_ambientais/estudos_ambientais/biomas/vetores/Biomas_250mil.zip
  * Metadados (PDF): https://geoftp.ibge.gov.br/informacoes_ambientais/estudos_ambientais/biomas/vetores/Metadados_Biomas_do_Brasil.pdf
  * Diretório de documentos: https://geoftp.ibge.gov.br/informacoes_ambientais/estudos_ambientais/biomas/documentos/
* **Observação operacional**: Páginas institucionais em `www.ibge.gov.br` e `servicodados.ibge.gov.br/api/docs` podem retornar HTTP 503 para navegadores/clientes automatizados por WAF; o servidor **`geoftp.ibge.gov.br`** responde diretamente com HTTP 200.
* **Uso recomendado no SIRDA 2.0**: Adotar o arquivo de **2025 (1:250.000)** como camada `dim_biomas_ibge` na Bronze/Silver, projetando para `EPSG:5880` nos cálculos de área/interseção e mantendo `EPSG:4326` para visualização e indexação **Uber H3**.

### 1.2. MapBiomas Brasil — Cobertura, Uso da Terra e Estatísticas por Bioma
* **Instituição**: Rede MapBiomas
* **Resolução espacial**:
  * **30 metros** (Landsat — **Coleção 11** LULC)
  * **10 metros** (Sentinel-2 — **Coleção 4** LULC)
* **Cobertura temporal**: Anual, **1985–2025** (41 anos mapeados na Coleção 11).
* **Formato e autenticação**:
  * **Estatísticas consolidadas por Bioma e UF (`.xlsx`)**: Download público direto, **sem autenticação**.
  * **Mapas anuais GeoTIFF (Drive Compartilhado)**: Download público direto, **sem autenticação**.
  * **Google Earth Engine (GEE) Assets + Toolkit de recorte**: Imagens multibanda (`projects/mapbiomas-public/assets/brazil/lulc/collection11/mapbiomas_brazil_collection11_coverage_v3` e `projects/mapbiomas-public/assets/brazil/lulc_10m/collection4/mapbiomas_10m_collection4_coverage_v1`); **exige conta gratuita no Google Earth Engine**.
* **URLs verificadas**:
  * Hub de Downloads: https://brasil.mapbiomas.org/downloads/
  * Planilha Biomas e Estados (Col. 11): https://brasil.mapbiomas.org/wp-content/uploads/sites/3/2026/08/MAPBIOMAS_BRAZIL-COL.11-BIOME_STATE.xlsx
  * GeoTIFFs (Drive): https://brasil.mapbiomas.org/downloads/mapas-para-download-geotiff/
  * Assets GEE: https://brasil.mapbiomas.org/downloads/assets-no-google-earth-engine/
  * Toolkit de recorte GEE: https://brasil.mapbiomas.org/downloads/baixe-mapas-recortados-geotiff-via-google-earth-engine/
* **Uso recomendado no SIRDA 2.0**: Mapear classes de cobertura vegetal por hexágono **H3 (resolução 7/9)** para atribuir o fator de inflamabilidade do combustível ($\beta_{\text{comb}}$) nos cálculos de propagação do fogo.

### 1.3. TerraBrasilis / PRODES (INPE) — Desmatamento e Limites por Bioma
* **Instituição**: Instituto Nacional de Pesquisas Espaciais (INPE)
* **Cobertura**: Todos os 6 biomas brasileiros (Amazônia, Cerrado, Caatinga, Pantanal, Mata Atlântica, Pampa), Amazônia Legal e Brasil (inclui camadas `Limites dos biomas` e pacotes atualizados até 2025/2026).
* **Formato e autenticação**: Shapefile (`.zip`) por bioma e GeoTIFF (`.zip`) para Brasil/Amazônia Legal/Cerrado; **download direto sem autenticação**.
* **URLs verificadas**:
  * Aplicação de mapas (modal `cloud_download`): https://terrabrasilis.dpi.inpe.br/app/map/deforestation
  * Painel Cerrado: https://terrabrasilis.dpi.inpe.br/app/dashboard/deforestation/biomes/cerrado/increments
  * Exemplos de pacotes diretos:
    * Brasil GeoTIFF: https://terrabrasilis.dpi.inpe.br/download/dataset/brasil-prodes/raster/prodes_brasil_2025_v20261020.zip
    * Cerrado GeoTIFF: https://terrabrasilis.dpi.inpe.br/download/dataset/cerrado-prodes/raster/prodes_cerrado_2026_v20261017.zip
    * Caatinga SHP: https://terrabrasilis.dpi.inpe.br/download/dataset/caatinga-prodes/vector/yearly_deforestation_biome_caatinga_v20260805.zip
    * Pantanal SHP: https://terrabrasilis.dpi.inpe.br/download/dataset/pantanal-prodes/vector/yearly_deforestation_biome_pantanal_v20260717.zip
* **Observação operacional**: A raiz `/` e `/geoserver/ows` apresentaram HTTP 502 durante a verificação, enquanto `/app/map/deforestation` e `/download/dataset/...` operaram normalmente.

---

## 2. Bases Meteorológicas de Ventos (Brasil e Global)

### 2.1. Quadro Comparativo Geral

| Base | Resolução Espacial | Temporal | Cobertura | Variáveis de Vento | Autenticação / Status Atual |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **NASA POWER API** | Grade **0,5° × 0,625°** | Horária / Diária / Mensal | **1981 – NRT (~2 dias)** | `WS10M`, `WD10M` (+ ajuste 10–300m) | **Sem token** (REST JSON/CSV/NetCDF) |
| **Open-Meteo** *(já catalogada)* | Grade ERA5 (~0,25°/0,1°) + previsão | Horária | **1940 – +16 dias** | `wind_speed_10m`, `wind_direction_10m`, `wind_gusts_10m` | **Sem chave** (uso acadêmico, FlatBuffers/JSON) |
| **INMET Histórico (ZIP)** | Pontual (estações automáticas) | Horária | **2000 – 2026** | Velocidade, rajada e direção | **Sem token e sem CAPTCHA** (download anual ZIP/CSV) |
| **INMET API REST** | Pontual (estações) | Horária / Diária | Atual / histórica | `VEN_VEL`, `VEN_RAJ`, `VEN_DIR` | **Exige Token** para séries (`/token/estacao/...`); `/estacoes/T` aberto |
| **Copernicus ERA5 (CDS)** | Grade **0,25° × 0,25°** | Horária | **1940 – presente (~5 dias)** | `10m u-component`, `10m v-component` | **Exige cadastro + Personal Access Token** (`cdsapi`) |
| **CPTEC/INPE BRAMS** | Grade **8 km** e **15 km** | Horária (previsão) | 2025–2026 | Componentes de vento em superfície/níveis | **Sem token** (`.grib2`) |
| **SONDA / INPE** | 21 estações (pontual) | 10 min | — | Documenta `ws10_avg`, `wd10_avg`, `ws25`, `ws50` | **Indisponível para vento no momento** (apenas dados solarimétricos liberados) |

---

### 2.2. Detalhamento por Fonte de Vento

#### A) NASA POWER API *(Principal complemento sem token ao Open-Meteo)*
* **Instituição**: NASA Langley Research Center (LaRC) — dados GMAO MERRA-2 e GEOS-IT.
* **Parâmetros de vento**: `WS10M` (*Wind Speed at 10 Meters*, m/s) e `WD10M` (*Wind Direction at 10 Meters*, graus), com opção de ajuste vertical (`wind-elevation` de 10 m a 300 m) no modo `Point`.
* **Resolução**: Grade **0,5° lat × 0,625° lon** (WGS84); `Point` suporta nível horário (`Hourly`), `Regional` (bounding box) suporta `Daily`/`Monthly`.
* **URLs verificadas**:
  * Portal API: https://power.larc.nasa.gov/api/pages/
  * Documentação Hourly: https://power.larc.nasa.gov/docs/services/api/temporal/hourly/
  * Exemplo de chamada REST (sem chave):
    ```text
    https://power.larc.nasa.gov/api/temporal/hourly/point?parameters=WS10M,WD10M&community=AG&longitude=-47.9&latitude=-15.8&start=20250101&end=20250102&format=JSON
    ```
* **Uso recomendado no SIRDA 2.0**: Excelente para validação cruzada com ERA5/Open-Meteo e *backfilling* histórico pontual nas coordenadas dos desligamentos do ONS (1981–presente), sem limite rígido de chave.

#### B) INMET — Dados Históricos Anuais, API REST e BDMEP
* **Instituição**: Instituto Nacional de Meteorologia (MAPA).
* **Mudança importante de acesso verificada na API**:
  * Endpoints de metadados (`/estacoes/T` para automáticas, `/estacoes/M` para convencionais) continuam **abertos (HTTP 200 JSON)**.
  * Endpoints de séries temporais agora exigem **token** (`/token/estacao/{YYYY-MM-DD}/{YYYY-MM-DD}/{CD_ESTACAO}/{TOKEN}`). Chamadas sem token retornam corpo vazio e token inválido retorna `"CHAVE INVÁLIDA!"`. A solicitação de token é feita via e-mail (`cadastro.act@inmet.gov.br`). O antigo link de manual da API retorna HTTP 404.
  * O portal web `tempo.inmet.gov.br` possui limite de 6 meses e **reCAPTCHA**.
* **Alternativa 100% aberta e ideal para Batch (`portal.inmet.gov.br/dadoshistoricos`)**:
  * **URL**: https://portal.inmet.gov.br/dadoshistoricos (ex.: `https://portal.inmet.gov.br/uploads/dadoshistoricos/2025.zip` e `2026.zip`).
  * Contém todas as estações automáticas do Brasil em arquivos CSV horários (2000–2026), **sem token e sem CAPTCHA**.
* **Uso recomendado no SIRDA 2.0**: Usar os pacotes ZIP anuais para construir uma série observada de superfície (*ground truth* de estação) na Bronze/Silver, além da API `apiprevmet3.inmet.gov.br/avisos/ativos` para alertas meteorológicos.

#### C) Copernicus ERA5 (Climate Data Store — CDS)
* **Instituição**: ECMWF / Copernicus Climate Change Service (C3S).
* **Resolução**: **0,25° × 0,25°** (horária, 1940–presente, latência ~5 dias).
* **Variáveis**: `10m u-component of wind` ($u_{10}$) e `10m v-component of wind` ($v_{10}$), a partir das quais se obtém módulo $\|\vec{W}\| = \sqrt{u_{10}^2 + v_{10}^2}$ e direção vetorial diretamente.
* **Autenticação**: Exige conta gratuita no CDS, aceite manual da licença CC-BY na página do dataset e Personal Access Token em `~/.cdsapirc` (`cdsapi>=0.7.7`).
* **URLs verificadas**:
  * Dataset: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels?tab=overview
  * Como usar API: https://cds.climate.copernicus.eu/how-to-api

#### D) CPTEC / INPE — Modelo BRAMS (8 km / 15 km) e Ventos GOES
* **BRAMS (`dataserver.cptec.inpe.br`)**: Previsão numérica regional para América do Sul em **8 km** (`ams_08km`) e **15 km** (`ams_15km`), saídas horárias em `.grib2`, HTTP direto sem autenticação.
  * URL: https://dataserver.cptec.inpe.br/dataserver_modelos/brams/ams_08km/brutos/
* **Ventos GOES (`dados.gov.br`)**: Vetores de vento derivados de satélite em formato `TXT` diário (`https://dados.gov.br/dados/conjuntos-dados/ventos`).

#### E) Projeto SONDA / INPE (Ressalva Documentada)
* **URL**: https://sonda.ccst.inpe.br/sobre_base.html
* Embora a documentação liste variáveis anemométricas de 10 min (`ws10_avg`, `wd10_avg`, `ws25_avg`, `ws50_avg`), o próprio portal informa explicitamente que **no momento apenas dados solarimétricos estão disponíveis para download**. Portanto, **não deve ser adotada** como fonte de vento operacional no SIRDA 2.0.

---

## 3. Síntese de Adoção na Arquitetura Medalhão (FCIS)

1. **Nova Dimensão Geoespacial (`dim_biomas_ibge`)**:
   * Ingestão do Shapefile **IBGE 2025 (1:250.000)** em `data/bronze/ibge/` → limpeza e indexação em Parquet (`EPSG:4326`) + pré-indexação **Uber H3** em `data/prata/dimensoes/`.
2. **Camada Meteorológica Híbrida (`fato_clima_vento`)**:
   * **Batch Histórico / Backtesting**: **INMET Dados Históricos (ZIP/CSV)** para observações em superfície + **NASA POWER (`WS10M`, `WD10M`)** / **Open-Meteo (ERA5)** em grade contínua para garantir 100% de cobertura espacial sobre qualquer LT ou Terra Indígena.
   * **Quase-Tempo-Real / Previsão**: **Open-Meteo Forecast** (16 dias, sem chave) + **INMET Avisos Ativos** (`apiprevmet3`).
3. **Regra Física de Conversão Vetorial**:
   * Atenção à convenção meteorológica: a direção do vento informada por INMET, NASA POWER e Open-Meteo indica **de onde o vento sopra** (*from*). Para o cálculo da elipse anisotrópica (*downwind*, **para onde** o fogo se propaga), deve-se somar $180^\circ \pmod{360^\circ}$ antes de calcular o produto escalar com o azimute do ativo crítico!
