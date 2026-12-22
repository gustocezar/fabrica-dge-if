# DEM-001 — Pipeline Medallion de Receita Diária de Pedidos (Databricks)

## Contexto de Negócio
Precisamos consolidar os eventos brutos de pedidos recebidos em JSON no Unity Catalog Volume (`/Volumes/${catalog}/raw_landing/orders`) em uma tabela Gold governada de receita diária por moeda (`gold_daily_orders_revenue`), pronta para consumo analítico e dashboards.

## Requisitos Iniciais
1. **Bronze (`bronze_orders_raw`):** ingestão incremental via Auto Loader sem alterar o payload bruto, adicionando `_ingested_at`.
2. **Silver (`silver_orders_clean`):**
   - Deduplicação idempotente por `order_id`, mantendo o registro com maior `updated_at`.
   - Normalização de `currency` e `status` para maiúsculas.
   - Cálculo de `net_amount = gross_amount - discount_amount` (rejeitar/quarentenar valores negativos ou status fora de `COMPLETED`, `REFUNDED`, `CANCELLED`).
   - Governança de PII: `customer_email` deve ser convertido em `customer_email_hash` (SHA-256) e a coluna original removida.
3. **Gold (`gold_daily_orders_revenue`):**
   - Granularidade: `(order_date, currency)`.
   - Apenas pedidos com status `COMPLETED` compõem `order_count`, `gross_revenue` e `net_revenue`.
   - Reconciliação financeira obrigatória entre Silver (`COMPLETED`) e Gold com tolerância `<= 0.001`.

## Provas Exigidas (L1–L3)
- **L1:** `databricks.yml` e contrato `orders_contract.yaml` válidos.
- **L2:** `pytest` passando 100% + `dq_runner.py` confirmando reconciliação, taxa de quarentena `<= 5%` e ausência de PII.
- **L3:** Execução do pipeline SDP Serverless no target `dev` com reconciliação de linhas.
