# ADR 007 — Estratégia Híbrida Polars/GeoPandas, Parquet na Prata e Deep Storage Compartilhado no Druid

- **Status:** Aprovado
- **Data:** 2026-12-15

---

## 1. Contexto e Problema

Com o crescimento do volume de dados na camada Prata (**15,27 milhões de focos** do INPE e **10,08 milhões de registros horários** do INMET), o uso exclusivo de Pandas + CSV gerava alto tempo de leitura, maior uso de RAM e desperdício em disco.

No Apache Druid 34.0 em Docker, dois problemas operacionais também se manifestaram:
1. Sem `druid_storage_storageDirectory` explícito, o `middlemanager` gravava segmentos em `/opt/druid/var/druid/segments` (volume privado `middle_var`), impedindo o `historical` de enxergar e carregar os segmentos das dimensões.
2. Com `middlemanager` limitado a `1.0 CPU / 1024M`, a ingestão em lote de `dim_hospitais_cnes.csv` (587.474 linhas) sofria *OOM Kill* (código `137`) quando concorria com os *supervisors* Kafka.

---

## 2. Decisão

1. **Estratégia Híbrida Polars + GeoPandas:**
   - Usar **`polars` (`pl.scan_csv` / `pl.scan_parquet`)** para leitura *lazy*, filtragem tabular, limpeza vetorizada e agregações antes de converter apenas o subconjunto necessário para `GeoPandas`/`Pandas` nas operações geométricas (`STRtree`, `sjoin`, `sjoin_nearest`, `to_crs`).
2. **Apache Parquet (`snappy`) como padrão na Camada Prata:**
   - Fatos (`fato_inpe_focos.parquet`, `fato_vento_inmet.parquet`, `fato_vento_nasa_power.parquet`) e dimensões são persistidos em **Parquet** na Prata (`data/prata/`). Arquivos CSV permanecem apenas onde exigidos por compatibilidade com *specs* batch/lookups URI do Druid.
3. **Deep Storage Compartilhado e Alocação Enxuta no Druid:**
   - Definir explicitamente `druid_storage_type: local` e `druid_storage_storageDirectory: /opt/shared/segments` em todos os nós Druid no `docker-compose.yaml`.
   - Adotar alocação enxuta (perfil *Balanced* em `.env` + `docker-compose.yaml`): `middlemanager` (`1.5 CPU / 1536M`), `historical` (`1.5 CPU / 1536M`) e `broker` (`1.5 CPU / 1280M`), mantendo os outros 7 serviços na baseline original.

---

## 3. Consequências

- **Ganhos:**
  - `fato_inpe_focos.parquet` (15,27M linhas) gerado em ~1,3 s; `fato_vento_inmet.parquet` (10,08M linhas) limpo e salvo em ~13,5 s (`82,22 MB`); `fato_vento_nasa_power.parquet` (516.960 linhas) em ~0,6 s (`6,98 MB`).
  - Todas as **7 dimensões** passam a concluir com `SUCCESS` sem erro `137` e gravam segmentos no volume compartilhado `/opt/shared/segments`.
- **Trade-offs:**
  - Manter `dim_*.csv` ao lado de `dim_*.parquet` apenas para consumo dos *lookups* URI do Druid até migração futura para Parquet/DuckDB direto.
