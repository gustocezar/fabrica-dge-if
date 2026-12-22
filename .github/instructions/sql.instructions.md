---
name: sql
applyTo: "**/*.sql"
---

# Databricks SQL Standards

- Always use explicit column lists in `SELECT` statements for Silver and Gold models (avoid `SELECT *` in production outputs).
- Qualify tables with three-part Unity Catalog names (`${catalog}.${schema}.table`) or parameterized views.
- Prefer `COALESCE`, explicit `CAST`, and deterministic deduplication (`QUALIFY ROW_NUMBER() OVER (...) = 1`).
- Document business grain and primary key in a header comment (`-- Grain: ... | PK: ...`).
