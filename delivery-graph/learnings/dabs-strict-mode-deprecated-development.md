---
title: "Databricks DABs --strict rejeita development: true em recursos de pipeline"
tags:
  - databricks
  - dabs
  - sdp
  - finops
  - validation
related_ids:
  - DEM-001
  - REQ-001
  - NODE-001
  - DEC-0001
date: "2026-12-22"
---

# Learning: Databricks DABs `--strict` Rejeita `development: true` no Recurso de Pipeline

- **Demanda:** `DEM-001`
- **Contexto:** Ao conectar `databricks.yml` ao profile `dbx-workshop` e executar `databricks bundle validate --strict --target dev` (Databricks CLI `v1.31.0`), o recurso `resources/orders_medallion.pipeline.yml` gerou warning bloqueante:
  `The "development" property of pipelines is deprecated. Use "mode: development" in your databricks.yml instead.`
- **Regra Reutilizável:** Nunca declarar `development: true` dentro de `resources/*.pipeline.yml`. Controlar sempre via `targets.<env>.mode: development | production` no `databricks.yml`.
- **Aplicação Futura:** Lida automaticamente em futuras demandas via `npx dge learnings --about "databricks dabs"` e incorporada à decisão Whyloom `DEC-0001`.
