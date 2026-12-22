---
name: databricks
applyTo: "**/databricks.yml,**/resources/**/*.yml,**/pipelines/**/*.py"
---

# Databricks DABs & SDP Standards

- Use **Serverless compute** (`serverless: true` for pipelines, `environments` for jobs) by default.
- Parameterize `catalog`, `schema`, `source_volume`, and `warehouse_id` via DABs `variables` — never hardcode environment names or secrets.
- Name resource files `<name>.<resource_type>.yml` under `resources/` and resolve relative paths with `../src/...`.
- Use `from pyspark import pipelines as dp` for Spark Declarative Pipelines and include explicit `@dp.expect*` data quality rules mapped to the dataset contract.
- Validate bundle changes with `databricks bundle validate --strict --target dev`.
