# Outcome Brief — DEM-002 (Power BI → Unity Catalog Metric View + Databricks App React)

- **Status:** `DONE`
- **Owner:** Engenharia de Dados / Fábrica Agêntica DGE-IF
- **Decision / Scope:** Migração da camada semântica `bi/orders_executive` (6 medidas DAX) para Unity Catalog Metric View (`YAML 1.1` + DABs SQL Job) e Databricks App React (`apps/orders_bi_app/`) no padrão **Analytics (`executor: "user"` OBO)**.
- **What Changed:**
  - Nota incremental em subpasta (`docs/raw_notes/bi_migration/DEM-002-pbi-to-databricks-app.md`) triada sem reler `DEM-001` (`406` tokens economizados).
  - Unity Catalog Metric View em `src/databricks_factory/metrics/orders_executive.metric_view.sql` + DABs SQL Job `resources/orders_metrics_deploy.job.yml`.
  - Validador de paridade `src/databricks_factory/metrics/metric_parity.py` + testes `tests/test_dem002_metric_view_and_app.py`.
  - Databricks App React completo em `apps/orders_bi_app/` (`app.yaml`, `config/metric-views/definitions.json`, filtros País/Ano, estados loading/empty/error, SQL `MEASURE()` e tabela de linhagem DAX→SQL).
- **Evidence:**
  - `[direct/pass]` `databricks bundle validate --strict --target dev` → `Validation OK!` (workspace `dbx-workshop`, incluindo `orders_metrics_deploy`).
  - `[direct/pass]` `metric_parity.py` → `passed: true`, `30/30` comparações em 5 fatias com `0.00%` de divergência.
  - `[direct/pass]` `apps/orders_bi_app` → `tsc --noEmit && vite build` (`310ms`, 0 erros) + app rodando ao vivo em `http://127.0.0.1:4180/`.
  - `[direct/pass]` `finops_gate.py` → `passed: true` cobrindo `orders_metrics_deploy`.
- **Risks & Next Action:** Deploy em nuvem (`databricks bundle deploy` / `databricks apps deploy`) mantido fora de escopo conforme aprovação humana; pronto para ativação quando o usuário autorizar o deploy em `dev`.
