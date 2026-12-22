---
last_validated: "2026-12-21"
domain: databricks
---

# Databricks Anti-Patterns (Flag on Sight)

1. **Hardcoded catalogs/schemas/secrets** in notebooks, SQL, or `resources/*.yml`. Always use `${var.catalog}`, `${var.schema}`, and Databricks Secrets.
2. **Legacy `import dlt` or classic clusters by default** when Serverless SDP (`pyspark.pipelines`) is supported.
3. **Mixing business transformation logic exclusively inside untestable notebook cells** — extract pure/modular functions so L2 tests prove correctness before cloud execution.
4. **Exposing raw PII in Gold tables** or omitting quarantine/drop expectations on Silver ingestion.
5. **Unbounded `SELECT *` in Gold views/tables** or missing idempotency on incremental batches.
6. **Over-partitioning small/medium Delta tables** instead of using Liquid Clustering (`cluster_by`).
