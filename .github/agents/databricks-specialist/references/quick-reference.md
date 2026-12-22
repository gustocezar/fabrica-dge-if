---
last_validated: "2026-12-21"
domain: databricks
---

# Databricks Quick Reference

## DABs Validation & Deploy
```bash
databricks bundle validate --strict --target dev
databricks bundle deploy --target dev
databricks bundle run orders_medallion_orchestrator --target dev
```

## Path Resolution in DABs
- Inside `databricks.yml`: `./src/...`
- Inside `resources/*.yml`: `../src/...`

## Spark Declarative Pipelines (SDP)
- Prefer `from pyspark import pipelines as dp`
- Use `@dp.table` for Bronze/Silver streaming tables and `@dp.materialized_view` for Gold aggregates
- Attach data quality rules with `@dp.expect`, `@dp.expect_or_drop`, or `@dp.expect_or_fail`
- Enable `serverless: true` and `photon: true` in `resources/*.pipeline.yml`

## Evidence Levels for Data Projects
- **L1 (Static):** `databricks bundle validate --strict`, YAML contract schema checks, `ruff` / `sqlfluff`
- **L2 (Deterministic):** `pytest` unit tests + local `dq_runner.py` contract checks (reconciliation, quarantine ratio, PII masking)
- **L3 (Live Execution):** `databricks bundle run` on `dev` target with row-count and metric reconciliation proof
