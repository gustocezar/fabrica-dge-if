# Release v2.0.0 — Evidência Física L3 em Cloud Databricks (`dbx-workshop`)

**Data da validação:** 2026-12-23  
**Workspace:** `https://<workspace-host>.cloud.databricks.com` (profile `dbx-workshop`, usuário `owner@example.com`)  
**Target DABs:** `dev` (`main.orders_medallion_dev`)  
**Serverless SQL Warehouse:** `<DATABRICKS_WAREHOUSE_ID>` (*Serverless Starter Warehouse*, `2X-Small`, `enable_serverless_compute: true`)  
**Veredito:** **L3 CLOUD PROVEN — 100% PASS**

---

## 1. Provisionamento e Deploy DABs (`--strict`)

| Etapa | Comando / Recurso | Evidência / Identificador | Status |
|---|---|---|---|
| Validação estrita DABs | `databricks bundle validate --strict --target dev` | `Validation OK!` (0 erros, 0 warnings) | **PASS** |
| Schema Unity Catalog | `CREATE SCHEMA IF NOT EXISTS main.orders_medallion_dev` | `statement_id: 01f1febc-e87f-12d2-ac6c-a31296835ea5` | **SUCCEEDED** |
| Volume Unity Catalog | `CREATE VOLUME IF NOT EXISTS main.orders_medallion_dev.raw_landing` | `statement_id: 01f1febc-f2ea-15d9-9624-3e7ac16e3bb0` | **SUCCEEDED** |
| Ingestão de massa sintética | `dbfs:/Volumes/main/orders_medallion_dev/raw_landing/orders_sample_l3.json` | 13 registros NDJSON (10 `COMPLETED`, 1 `CANCELLED`, 1 `REFUNDED`, 1 inválido com status `INVALID_STATUS` e net negativo) | **UPLOADED** |
| Deploy DABs (`dev`) | `databricks bundle deploy --target dev` | Deployment `2241197902542020?version=1` (`3 created`: `pipelines.orders_medallion_sdp`, `jobs.orders_metrics_deploy`, `jobs.orders_medallion_orchestrator`) | **PASS** |

---

## 2. Execução do Pipeline Serverless SDP (`orders_medallion_sdp`)

- **Pipeline ID:** `d91d6bef-bb81-4479-8271-50928074b950`
- **Update ID:** `0e496ba2-929b-4070-bf6f-6d5b51142183`
- **Duração total Serverless:** `1m14s`
- **Status:** `COMPLETED` (4/4 fluxos concluídos na primeira execução)

### Contagem de Linhas & Qualidade (`statement_id: 01f1febd-8b0c-1b27-b746-a5c0c1700397`)

| Tabela Unity Catalog (`main.orders_medallion_dev`) | Linhas | Validação |
|---|---|---|
| `bronze_orders_raw` | **13** | Auto Loader (`cloudFiles`) ingeriu 100% da landing JSON |
| `silver_orders_clean` | **12** | `@dp.expect_or_drop` descartou exatamente 1 linha inválida (`ORD-2026-BAD`) |
| `gold_daily_orders_revenue` | **9** | Apenas pedidos `COMPLETED` (10 pedidos em 9 chaves data×moeda); `CANCELLED` e `REFUNDED` excluídos |
| `gold_orders_daily` | **9** | Visão executiva por `order_date` (`DATE`) e `country_code` (`BR`, `US`, `MX`) |

### Governança de PII & Liquid Clustering (`statement_id: 01f1febd-8d72-184a-9e0b-3e132c6a1a81`)

- `DESCRIBE TABLE main.orders_medallion_dev.silver_orders_clean`:
  - `customer_email_hash` (`string`): **PRESENTE** (SHA-256 aplicado em trânsito)
  - `customer_email`: **AUSENTE** (removida antes da persistência)
  - `# Clustering Information`: `order_date`, `currency` (**Liquid Clustering ativo**)

---

## 3. Deploy e Consulta Ao Vivo da Unity Catalog Metric View (`YAML 1.1`)

- **Job Run:** `jobs/565321642613363/runs/373512239228259`
- **Objeto criado:** `main.orders_medallion_dev.orders_executive_metrics` (`WITH METRICS LANGUAGE YAML`, `version: 1.1`)
- **Status:** `TERMINATED SUCCESS` (`4s`)

### 3.1 Medidas Composáveis por País (`statement_id: 01f1febd-8f5a-1fa2-abd4-6ed9c6920e1b`)

| Country Code | Gross Revenue | Net Revenue | Completed Orders | Average Ticket | Net Margin % |
|---|---:|---:|---:|---:|---:|
| `BR` | `12,950.00` | `11,655.00` | `5` | `2,331.00` | `90.00%` |
| `US` | `6,830.00` | `6,165.00` | `3` | `2,055.00` | `90.26%` |
| `MX` | `4,000.00` | `3,600.00` | `2` | `1,800.00` | `90.00%` |
| **Total** | **`23,780.00`** | **`21,420.00`** | **`10`** | **`2,142.00`** | **`90.08%`** |

### 3.2 Medida de Janela Cumulativa `Net Revenue YTD` (`statement_id: 01f1febd-a361-181c-be80-c97d390e78d9`)

| Order Year | Order Date | Net Revenue | Net Revenue YTD |
|---:|---|---:|---:|
| `2025` | `2025-12-15` | `1,125.00` | `1,125.00` |
| `2025` | `2025-12-20` | `900.00` | `2,025.00` |
| `2026` | `2026-01-10` | `3,600.00` | `3,600.00` |
| `2026` | `2026-01-18` | `2,790.00` | `6,390.00` |
| `2026` | `2026-02-05` | `1,665.00` | `8,055.00` |
| `2026` | `2026-02-14` | `3,780.00` | `11,835.00` |
| `2026` | `2026-02-22` | `2,475.00` | `14,310.00` |
| `2026` | `2026-03-04` | `1,935.00` | `16,245.00` |
| `2026` | `2026-03-15` | `3,150.00` | `19,395.00` |

> Reinício automático do acumulado na virada de ano fiscal (`2025 → 2026`) comprovado em SQL Warehouse Serverless.

---

## 4. Telemetria FinOps Ao Vivo (`system.billing.usage`)

- **Statement ID:** `01f1febd-91ee-1cad-bcce-b504ad94e261` (últimos 7 dias no workspace `dbx-workshop`):
  - `SQL` (`PREMIUM_SERVERLESS_SQL_COMPUTE_US_EAST_OHIO`): `108.1484` DBUs
  - `GENIE` (`GENIE_FREE_USAGE`): `92.7236` DBUs
  - `JOBS` (`PREMIUM_JOBS_SERVERLESS_COMPUTE_US_EAST_OHIO`): `57.7108` DBUs
  - `DEFAULT_STORAGE`: `51.2650` DBUs
  - `APPS`: `28.6569` DBUs
  - `LAKEBASE`: `10.2858` DBUs
  - `PREDICTIVE_OPTIMIZATION`: `8.9668` DBUs
  - `DATA_QUALITY_MONITORING`: `7.8095` DBUs
  - `NETWORKING`: `2.3261` DBUs
  - `DLT`: `1.1071` DBUs

---

## 5. Conclusão de Maturidade v2.0.0

Com a execução L3 concluída em cloud real, a fábrica atinge **maturidade ponta a ponta**:
- **L1 (Estático):** Lint, contrato YAML, `validate-factory-spec.py`, `pbi-tmdl-gate.py`, `finops_gate.py`, `validate-archflow-versioning.py`.
- **L2 (Local Determinístico):** `pytest` completo (transformações Medallion, paridade DAX↔Metric View 30/30, smoke `--smoke` dos apps React+Node, holdouts).
- **L3 (Cloud Real Databricks):** DABs deploy `--strict`, Serverless SDP Bronze→Silver→Gold com descarte de dados inválidos e hash SHA-256 de PII, Unity Catalog Metric View YAML 1.1 ao vivo (6/6 medidas `MEASURE()`) e governança FinOps via `system.billing.usage`.
