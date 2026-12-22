# Learning: Databricks DABs `--strict` Rejeita `development: true` no Recurso de Pipeline

- **Demanda:** `DEM-001`
- **Contexto:** Ao conectar `databricks.yml` ao profile `dbx-workshop` e executar `databricks bundle validate --strict --target dev` (Databricks CLI `v1.31.0`), o recurso `resources/orders_medallion.pipeline.yml` gerou warning bloqueante:
  `The "development" property of pipelines is deprecated. Use "mode: development" in your databricks.yml instead.`
- **Regra Reutilizável:** Nunca declarar `development: true` dentro de `resources/*.pipeline.yml`. Controlar sempre via `targets.<env>.mode: development | production` no `databricks.yml`.
- **Aplicação Futura:** Incorporada à decisão Whyloom `0001-serverless-medallion-pure-transforms` e às validações automáticas L1 da fábrica.
