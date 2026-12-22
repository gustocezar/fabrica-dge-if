---
name: data-contracts
applyTo: "**/contracts/**/*.yaml,**/contracts/**/*.yml"
---

# Data Contract Standards

Every Medallion dataset must declare a YAML contract containing:
- `dataset` (`name`, `catalog`, `schema`, `owner`, `medallion_layers`)
- `sla` (`freshness_hours`, `idempotent`)
- `governance` (`pii_columns`, `pii_policy`)
- `schema` (`primary_key`, `not_null`, domain constraints)
- `quality_thresholds` (`max_quarantine_ratio`, `reconciliation_tolerance`)
