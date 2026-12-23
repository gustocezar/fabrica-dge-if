---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-002 Power BI to Unity Catalog Metric View and Databricks React App
description: Migrate OrdersExecutive Power BI semantic layer to a governed Unity Catalog Metric View (YAML 1.1) and build a Databricks App React UI with numerical parity proofs.
tags: [intentwise, delivery, databricks, metric-views, databricks-apps, powerbi]
timestamp: 2026-12-23T03:54:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Centralizar as 6 métricas executivas do dashboard Power BI `bi/orders_executive` (`Gross Revenue`, `Net Revenue`, `Completed Orders`, `Average Ticket`, `Net Margin %`, `Net Revenue YTD`) em uma **Unity Catalog Metric View** governada (YAML `1.1`, medidas compostas via `MEASURE()`, deploy via DABs SQL Job) e entregar um **Databricks App React/TypeScript** (`apps/orders_bi_app/`) com `config/metric-views/definitions.json`, filtros interativos, gráficos e painel auditável de paridade **DAX → Metric View SQL**.

## Outcome

A Unity Catalog Metric View (`orders_executive_metrics`) foi definida em SQL+YAML `1.1` versionado e orquestrada via DABs (`databricks bundle validate --strict --target dev` = `Validation OK!`), a paridade numérica entre as 6 medidas DAX e a Metric View fechou com divergência `0.00%` em 30 comparações multi-fatia, e o Databricks App React (`apps/orders_bi_app/`) compilou em 310ms e rodou ao vivo em `http://127.0.0.1:4180/`.

## Target Experience

```text
bi/orders_executive (PBIP/TMDL + PBIR 2.15)
  -> src/databricks_factory/metrics/orders_executive.metric_view.sql (UC Metric View YAML 1.1)
  -> resources/orders_metrics_deploy.job.yml (DABs SQL Job)
  -> src/databricks_factory/metrics/metric_parity.py (L2 DAX == UC Metric View 0.00% diff)
  -> apps/orders_bi_app/ (Databricks App React + config/metric-views/definitions.json)
```

Usuários executivos filtram por País e Ano no app React, visualizam os KPIs migrados com estados explícitos (loading/empty/error) e inspecionam a linhagem exata **DAX Original → Unity Catalog Metric View SQL**.

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Filtro por País ou Ano no App React | KPIs e gráfico de barras recalculam sobre a Metric View | Paridade `0.00%` provada em `metric_parity.py` e `tests/test_dem002_metric_view_and_app.py` |
| Combinação de filtros sem registros (`MX + 2025`) | Estado vazio amigável com botão para restaurar filtros | Coberto no componente React (`apps/orders_bi_app/src/App.tsx`) |
| `databricks bundle validate --strict --target dev` | Saída `Validation OK!` incluindo `orders_metrics_deploy` | Bundle DABs conforme sem propriedades depreciadas |

## Experience Rules

- Todas as 6 medidas DAX do `bi/orders_executive` possuem definição correspondente na Unity Catalog Metric View (`version: 1.1`) usando `MEASURE()` para razões compostas.
- O manifesto `apps/orders_bi_app/config/metric-views/definitions.json` configura `executor: "user"` (OBO) para respeitar governança Unity Catalog.
- Nenhum segredo ou PAT hardcoded existe no app ou nos arquivos SQL/YAML.

## Success Scenario

Sobre o dataset de pedidos Medallion (BR, US, MX em 2025–2026), `metric_parity.py` comprovou divergência `0.00%` nas 6 métricas (30 comparações), `databricks bundle validate --strict --target dev` retornou `Validation OK!`, e `apps/orders_bi_app/` compilou e renderizou ao vivo com zero erros.

## Consequential Decisions

### D001 — Padrão de acesso a dados do App: Analytics (SQL Warehouse + UC Metric View)

Choice: Usar o padrão **Analytics** (`config/metric-views/definitions.json` + SQL Warehouse + `executor: "user"`) em vez de Lakebase synced tables.

Rationale: Dashboard executivo somente-leitura com KPIs, gráficos agregados e filtros analíticos (aprovado explicitamente pelo usuário no Data Access Decision Gate).

Evidence basis: repository

Sources: `docs/raw_notes/bi_migration/DEM-002-pbi-to-databricks-app.md`, `apps/orders_bi_app/config/metric-views/definitions.json`.

Applicability: Aplicável a toda migração de relatórios Power BI somente-leitura para Databricks Apps.

### D002 — Deploy da Metric View via DABs SQL Job (`sql_task`)

Choice: Versionar `src/databricks_factory/metrics/orders_executive.metric_view.sql` e orquestrá-lo via `resources/orders_metrics_deploy.job.yml` (sem usar `development: true`, conforme aprendizado da `DEM-001`).

Rationale: DABs não possui recurso nativo `metric_view`; o padrão oficial Databricks é um job SQL gerenciado pelo bundle.

Evidence basis: repository

Sources: `delivery-graph/learnings/dabs-strict-mode-deprecated-development.md`, `resources/orders_metrics_deploy.job.yml`.

Applicability: Garante deploy reproduzível e validável via `databricks bundle validate --strict`.

## Constraints

- Escopo aprovado pelo usuário: `bundle validate --strict` + provas locais L1/L2 + App React ao vivo localmente (sem `databricks bundle deploy` na nuvem).
- Manter compatibilidade com a suíte existente (`DEM-001` intacta com 4/4 nós `done`).

## Delivery Strategy Expectations

- Validar L1 (`orders_executive.metric_view.sql`, `definitions.json`, `databricks bundle validate --strict`) e L2 (`metric_parity.py`, `pytest`, `tsc --noEmit && vite build`), gravando evidências físicas em `delivery-graph/demands/DEM-002/evidence/`.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Maintainability Expectations

- Qualquer nova medida adicionada em `bi/orders_executive` é verificada automaticamente por `metric_parity.py` e `tests/test_dem002_metric_view_and_app.py`.

## Acceptance Criteria

### AC01 — Unity Catalog Metric View YAML 1.1 válida + DABs `--strict` OK

Expected: `orders_executive.metric_view.sql` segue sintaxe YAML `1.1` com `MEASURE()` para razões e `databricks bundle validate --strict --target dev` retorna `Validation OK!`.

Sources: `docs/raw_notes/bi_migration/DEM-002-pbi-to-databricks-app.md`, `resources/orders_metrics_deploy.job.yml`.

Required evidence: L1

Planned verification: Validar YAML embutido no SQL, validar `finops_gate.py` e executar `databricks bundle validate --strict --target dev`.

Observed evidence: L1

Result: PASS

Evidence: `databricks bundle validate --strict --target dev` retornou `Validation OK!` em `dbx-workshop` com `orders_metrics_deploy` incluído e `finops_gate.py` retornou `"passed": true` sem achados.

### AC02 — Paridade numérica 100% (`<= 0.01%`) entre Power BI DAX e UC Metric View

Expected: Todas as 6 medidas do `bi/orders_executive` fecham com divergência `<= 0.01%` no teste determinístico `metric_parity.py` (total e fatiado por País e Ano).

Sources: `bi/orders_executive/`, `src/databricks_factory/metrics/metric_parity.py`.

Required evidence: L2

Planned verification: Executar `.venv/bin/python src/databricks_factory/metrics/metric_parity.py` e `.venv/bin/python -m pytest -v`.

Observed evidence: L2

Result: PASS

Evidence: `metric_parity.py` retornou `"passed": true` com `30` comparações em 5 fatias e `max_diff_pct: 0.0` (0.00% de divergência).

### AC03 — Databricks App React (`apps/orders_bi_app/`) compilado, com `definitions.json` e verificado ao vivo

Expected: `apps/orders_bi_app/` possui `app.yaml`, `config/metric-views/definitions.json` (`executor: "user"`), passa em `tsc --noEmit && npm run build` e renderiza KPIs, filtros, gráfico e linhagem DAX→SQL sem erros.

Sources: `apps/orders_bi_app/`, `docs/raw_notes/bi_migration/DEM-002-pbi-to-databricks-app.md`.

Required evidence: L2

Planned verification: Executar `npx tsc --noEmit && npm run build` em `apps/orders_bi_app/` e inspecionar renderização ao vivo no navegador.

Observed evidence: L2

Result: PASS

Evidence: `tsc --noEmit && vite build` concluiu em 310ms com 0 erros, `node --check server/index.mjs` passou e o app subiu ao vivo em `http://127.0.0.1:4180/`.

## Agent Autonomy

All implementation decisions not constrained above remain delegated to the implementation agent.

## Anticipated Change Surface

```text
docs/raw_notes/bi_migration/DEM-002-pbi-to-databricks-app.md [create]
.intentwise/completed/IW-002-pbi-to-databricks-app.md [create]
src/databricks_factory/metrics/orders_executive.metric_view.sql [create]
src/databricks_factory/metrics/metric_parity.py [create]
resources/orders_metrics_deploy.job.yml [create]
apps/orders_bi_app/ [create]
tests/test_dem002_metric_view_and_app.py [create]
delivery-graph/graph.json [modify]
delivery-graph/demands/DEM-002/ [create]
```

## Actual Change Surface

```text
docs/raw_notes/bi_migration/DEM-002-pbi-to-databricks-app.md [created]
.intentwise/completed/IW-002-pbi-to-databricks-app.md [created]
src/databricks_factory/metrics/orders_executive.metric_view.sql [created]
src/databricks_factory/metrics/metric_parity.py [created]
resources/orders_metrics_deploy.job.yml [created]
apps/orders_bi_app/ [created]
tests/test_dem002_metric_view_and_app.py [created]
delivery-graph/graph.json [modified]
delivery-graph/demands/DEM-002/ [created]
delivery-graph/reports/DEM-002-outcome-brief.md [created]
```

## Delivery Retrospective

### Implementation Summary

Executamos a `DEM-002` ponta a ponta usando o Inventário Incremental Zero-LLM (poupando releitura da `DEM-001`), traduzimos as 6 medidas DAX do `bi/orders_executive` para uma Unity Catalog Metric View (YAML `1.1`) orquestrada por DABs SQL Job, comprovamos paridade numérica `0.00%` em 30 comparações e entregamos o Databricks App React (`apps/orders_bi_app/`) com `app.yaml`, `config/metric-views/definitions.json` (`executor: "user"`), estados *loading/empty/error* e linhagem DAX→SQL inspecionável.

### How It Works

A camada semântica reside em `src/databricks_factory/metrics/orders_executive.metric_view.sql` (YAML `1.1`, `MEASURE()` composável) e é vinculada ao App React via `config/metric-views/definitions.json`. Localmente o servidor Node usa o mesmo motor de paridade determinístico (`metric_parity.py`), alternando para SQL Warehouse quando `DATABRICKS_WAREHOUSE_ID` está presente no runtime Databricks Apps.

### Autonomous Decisions

#### Reutilização de `MEASURE()` composável para razões (Average Ticket e Net Margin %)

Decision: Definir `Gross Revenue`, `Net Revenue` e `Completed Orders` como medidas atômicas e compor `Average Ticket` e `Net Margin %` via `TRY_DIVIDE(MEASURE(...), MEASURE(...))`.

Why: Garante re-agregação correta em qualquer grão de dimensão consultado por SQL, Genie ou Databricks Apps.

Alternative considered: Expressão inline sem `MEASURE()`.

Rejected because: Menos reutilizável e mais sujeita a erro de composição em consultas de BI/Genie.

Drawbacks: Exige DBR 17.2+ no SQL Warehouse de destino.

### Drawbacks and Residual Risks

- Deploy em nuvem (`databricks bundle deploy` / `databricks apps deploy`) permanece fora do escopo aprovado nesta rodada (`validate --strict` + validação local ao vivo).

### Verification Summary

- AC01: PASS (L1 — `databricks bundle validate --strict --target dev` = `Validation OK!` + `finops_gate.py` PASS)
- AC02: PASS (L2 — `metric_parity.py` = `30/30` comparações com `0.00%` de divergência)
- AC03: PASS (L2 — `apps/orders_bi_app` `tsc --noEmit && vite build` 310ms + servidor ao vivo em `http://127.0.0.1:4180/`)

## Knowledge Promotion

- Consolidado padrão de migração Power BI PBIP → Unity Catalog Metric View (YAML `1.1` via DABs `sql_task`) + Databricks App React (`config/metric-views/definitions.json` com `executor: "user"` OBO).
