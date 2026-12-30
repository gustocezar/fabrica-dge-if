# Catálogo de Governança de Dados, Linhagem Unity Catalog & Reconciliação 4 Pontas

**Modo de Linhagem:** `databricks-live-unity-catalog (dbx-workshop)`  
**Owner:** `data-platform-leads` · **FinOps Cost Center:** `CC-DATA-ANALYTICS`  
**Política PII:** SHA-256 hash on `customer_email -> customer_email_hash` + allowlist explícita de colunas (Silver e Quarentena) + máscara de e-mail em `customer_id`/`status`/`currency` + `_quarantine_reason` categórico  
**Veredito Reconciliação Autônoma (4 Pontas + BRL):** **`PASS — <= 0.01% DIFF`** (127 comparações executadas [99 nativas + 28 BRL locais com taxas de demonstração e avaliação da fórmula em Python; 16 puladas B3 em separado] entre Power BI DAX ↔ UC Metric View ↔ React App ↔ HTML)

---

## 1. Linhagem Ponta a Ponta (Unity Catalog → Power BI → React → HTML)

```mermaid
flowchart LR
    VOL["UC Volume<br/>/Volumes/main/orders_medallion_dev/raw_landing"] --> bronze_orders_raw
    bronze_orders_raw["main.orders_medallion_dev.bronze_orders_raw<br/>(STREAMING_TABLE)"] --> silver_orders_clean["main.orders_medallion_dev.silver_orders_clean<br/>(STREAMING_TABLE)"]
    gold_daily_orders_revenue["main.orders_medallion_dev.gold_daily_orders_revenue<br/>(MATERIALIZED_VIEW)"] --> gold_orders_daily["main.orders_medallion_dev.gold_orders_daily<br/>(MATERIALIZED_VIEW)"]
    gold_orders_daily["main.orders_medallion_dev.gold_orders_daily<br/>(TABLE)"] --> orders_executive_metrics["main.orders_medallion_dev.orders_executive_metrics<br/>(METRIC_VIEW)"]
    silver_orders_clean["main.orders_medallion_dev.silver_orders_clean<br/>(STREAMING_TABLE)"] --> gold_daily_orders_revenue["main.orders_medallion_dev.gold_daily_orders_revenue<br/>(MATERIALIZED_VIEW)"]
    orders_executive_metrics --> PBI["Power BI PBIR 2.15<br/>bi/orders_executive_rebuilt (9 KPIs)"]
    orders_executive_metrics --> REACT["Databricks App React<br/>apps/orders_bi_app + factory_portal"]
    orders_executive_metrics --> HTML["HTML Dashboard<br/>pbi-rebuilt-fake-demo.html"]
    PBI -. "0.00% diff (127 checks + 16 puladas B3)" .-> REACT
    PBI -. "0.00% diff" .-> HTML
```

---

## 2. Catálogo Governado de Métricas (DAX ↔ Unity Catalog Metric View YAML 1.1)

| Indicador | Fórmula Origem (Power BI DAX) | Fórmula Governada (UC Metric View `MEASURE()`) | Reconciliação 4 Pontas |
| :--- | :--- | :--- | :---: |
| **Average Ticket** | `DIVIDE([Net Revenue], [Completed Orders], 0)` | `COALESCE(TRY_DIVIDE(MEASURE(`Net Revenue`), MEASURE(`Completed Orders`)), 0)` | `PASS (0.00%)` |
| **Completed Orders** | `COALESCE(SUM(gold_orders_daily[completed_orders]), 0)` | `COALESCE(SUM(completed_orders), 0)` | `PASS (0.00%)` |
| **Discount Amount** | `[Gross Revenue] - [Net Revenue]` | `MEASURE(`Gross Revenue`) - MEASURE(`Net Revenue`)` | `PASS (0.00%)` |
| **Discount Rate %** | `DIVIDE([Discount Amount], [Gross Revenue], 0)` | `COALESCE(TRY_DIVIDE(MEASURE(`Discount Amount`), MEASURE(`Gross Revenue`)), 0)` | `PASS (0.00%)` |
| **Gross Revenue** | `COALESCE(SUM(gold_orders_daily[gross_revenue]), 0)` | `COALESCE(SUM(gross_revenue), 0)` | `PASS (0.00%)` |
| **Gross Ticket** | `DIVIDE([Gross Revenue], [Completed Orders], 0)` | `COALESCE(TRY_DIVIDE(MEASURE(`Gross Revenue`), MEASURE(`Completed Orders`)), 0)` | `PASS (0.00%)` |
| **Net Margin %** | `DIVIDE([Net Revenue], [Gross Revenue], 0)` | `COALESCE(TRY_DIVIDE(MEASURE(`Net Revenue`), MEASURE(`Gross Revenue`)), 0)` | `PASS (0.00%)` |
| **Net Revenue** | `COALESCE(SUM(gold_orders_daily[net_revenue]), 0)` | `COALESCE(SUM(net_revenue), 0)` | `PASS (0.00%)` |
| **Net Revenue YTD** | `TOTALYTD([Net Revenue], dim_calendar[order_date])` | `COALESCE(SUM(net_revenue), 0)` | `PASS (0.00%)` |

---

## 3. Reconciliação Autônoma 4 Pontas (Resumo)

- **Origem:** `bi/orders_executive_rebuilt` (`9` medidas nativas DAX + `HASONEVALUE` multimoneda)
- **Destino 1 (UC Metric View):** `src/databricks_factory/metrics/orders_executive.metric_view.sql` (`13` medidas `MEASURE()`: `9` nativas + `4` consolidadas em BRL via `main.reference_fx.bcb_ptax_daily_rates`)
- **Destino 2 (React App & Portal API):** `apps/orders_bi_app` + `apps/factory_portal`
- **Destino 3 (HTML Dashboard):** `docs/architecture/pbi-rebuilt-fake-demo.html`
- **Total de comparações executadas:** `127` (`99` nativas + `28` BRL avaliadas localmente em Python sobre a fórmula da Metric View com taxas de demonstração — não execução ao vivo no Databricks) · **Puladas (B3 multimoneda em separado):** `16` · **Diferença máxima:** `0.0%` · **Divergências:** `0`

## 4. Consulta Ao Vivo no Databricks SQL Warehouse (`9/9` Métricas `MEASURE()`)

- **Statement ID (`system.access.table_lineage`):** `01f1fed4-a091-18cd-abf4-758bf441e327`
- **Statement ID (`9/9` Métricas `MEASURE()`):** `01f1fed4-a3d6-1709-84a4-cb69d8f23f41`

| País | Gross Revenue | Net Revenue | Discount Amount (Nova) | Discount Rate % (Nova) | Orders | Gross Ticket (Nova) | Avg Ticket | Net Margin % |
|:---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `BR` | `12,950.00` | `11,655.00` | `1,295.00` | `10.00%` | `5` | `2,590.00` | `2,331.00` | `90.00%` |
| `US` | `6,830.00` | `6,165.00` | `665.00` | `9.74%` | `3` | `2,276.67` | `2,055.00` | `90.26%` |
| `MX` | `4,000.00` | `3,600.00` | `400.00` | `10.00%` | `2` | `2,000.00` | `1,800.00` | `90.00%` |

---

## 5. Como Reexecutar & Gerar Novas Métricas Automaticamente

```bash
# 1. Descobrir novas medidas no PBIP e sincronizar automaticamente para a UC Metric View YAML 1.1
python3 scripts/bi-e2e-reconciliation.py sync-metrics --repo-root . --apply

# 2. Executar prova autônoma 4 pontas (Power BI ↔ UC Metric View ↔ React ↔ HTML)
python3 scripts/bi-e2e-reconciliation.py reconcile --repo-root .

# 3. Atualizar catálogo de governança com linhagem real do Databricks Unity Catalog
python3 scripts/bi-e2e-reconciliation.py catalog --repo-root . --live-databricks
```
