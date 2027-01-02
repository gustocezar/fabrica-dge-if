---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-026 Evolução v6.1.0 — Mapeador M para Unity Catalog, Data Binder HTML/React e Planejador DAX Assistido
description: Add assisted Power Query M to Unity Catalog source mapper, validated dados.json to HTML/React data binder CLI, and human-approved DAX complex planner (M:N bridge, SUMX 2-stage CTE, RANKX/TopN), integrated into pbi-migration-orchestrator.py and synchronized across v6.1.0 docs/decks/Portal.
tags: [intentwise, delivery, powerbi, v6.1.0, unity-catalog, data-binder, dax-planner]
timestamp: 2027-01-02T00:05:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Acelerar a migração real de relatórios Power BI para Databricks e Apps HTML/React sem abrir mão da regra de zero aproximação silenciosa: sugerir origens Unity Catalog direto do Power Query (M), vincular `dados.json` validado aos 4 estilos de dashboard HTML e ao React TSX com 1 comando (`pbi-bind-data.py`), e gerar planos SQL revisáveis para medidas DAX complexas bloqueadas em `pending`.

## Outcome

- `src/databricks_factory/powerbi/powerquery_uc_mapper.py` extraindo sugestões de origem M (`Databricks.Catalogs`, `Sql.Database`, fontes externas) sempre aguardando confirmação humana.
- `src/databricks_factory/powerbi/data_binder.py` e `scripts/pbi-bind-data.py` vinculando `dados.json` ou saída do `dbx-sql-executor.py` em `bound_dashboard.html` (4 modelos visuais + filtros DOM + guarda multimoneda) e `BoundDashboardData.ts`, bloqueando `truncated: true`, `failed` e `NaN`/`Infinity`.
- `src/databricks_factory/powerbi/dax_assisted_planner.py` gerando planos SQL revisáveis (`requires_human_approval: true`) para `M:N`, `SUMX` e `RANKX`/`Top N` sem alterar o status `pending` das medidas bloqueadas.
- Integração completa em `scripts/pbi-migration-orchestrator.py`, suíte TDD `tests/test_v610_pbi_evolution.py` (incl. validação PySpark do CTE gerado) e sincronia `v6.1.0` nos dois repositórios.

## Target Experience

```text
Engenheiro ou Analista envia .pbit ou .pbix ao orquestrador v6.1.0
  -> Extrai sugestoes de origem Unity Catalog a partir do Power Query M (aguardando confirmacao humana)
  -> Gera planos SQL revisaveis para medidas DAX em pending (M:N, SUMX, RANKX) mantendo status pending
  -> Apos executar SQL via dbx-sql-executor.py, roda scripts/pbi-bind-data.py para ligar dados.json validado
  -> Recebe bound_dashboard.html (4 estilos visuais) e BoundDashboardData.ts sem truncamento nem NaN silencioso
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Expressão M com `Databricks.Catalogs` / `Sql.Database` / Excel | Classifica `source_kind`, sugere `uc_fqn` e marca `suggested_awaiting_confirmation` | Provado em `tests/test_v610_pbi_evolution.py` |
| Execução de `pbi-bind-data.py` com dados limpos vs. truncados/`NaN` | Gera `bound_dashboard.html` + `BoundDashboardData.ts` para dados válidos; bloqueia visuais truncados ou com `NaN`/`Infinity` | Provado em `tests/test_v610_pbi_evolution.py` |
| Medida DAX `pending` (`M:N`, `SUMX`, `RANKX`) | Mantém `status: pending` e gera plano SQL com `requires_human_approval: true`; CTE de `SUMX` validado em PySpark | Provado em `tests/test_v610_pbi_evolution.py` |

## Experience Rules

- Nunca marcar uma sugestão de origem M como `confirmed` sem confirmação humana explícita.
- Nunca promover uma medida DAX bloqueada de `pending` para `translated` no planejador assistido.
- Nunca exibir dados `truncated: true`, `failed` ou `NaN`/`Infinity` como completos no `bound_dashboard.html`.
- Escopo explícito protegido: `src/databricks_factory/powerbi/`, `scripts/pbi-bind-data.py`, `scripts/pbi-migration-orchestrator.py`, `scripts/setup-windows.ps1`, `apps/factory_portal/`, `tests/test_v550_release_maturity.py`, `tests/test_v610_pbi_evolution.py`, `docs/`, `README.md`.

## Success Scenario

Todos os testes TDD (`test_v610_pbi_evolution.py` + suíte completa), `ruff`, `validate-factory-spec.py`, Flow Gate, DGE Evidences `--rerun` e CI `2/2` GREEN passam nos dois repositórios, releases `v6.1.0` são publicadas e `fabrica-dge-portal-dev` roda na `v6.1.0`.

## Consequential Decisions

### D001 — Assistência Estruturada sem Quebrar Zero Aproximação Silenciosa

Choice: Separar estritamente `sugestão/plano assistido` (`suggested_awaiting_confirmation` e `requires_human_approval: true`) de `confirmado/homologado`, bloqueando truncamento e valores não finitos no `data_binder.py`.

Rationale: Entrega ganho real de produtividade na migração Power BI mantendo 100% da integridade auditável estabelecida nas Rodadas 1–6.

Evidence basis: user-request

Sources: `docs/raw_notes/DEM-026-v610-pbi-evolution.md`.

Applicability: `src/databricks_factory/powerbi/`, `scripts/pbi-bind-data.py`, `scripts/pbi-migration-orchestrator.py`.

## Constraints

- Não alterar `docs/GENIE-PARITY-PROOF.json` nem tags históricas (`v5.0.0`..`v6.0.0`).
- Não enfraquecer nenhum teste existente.

## Delivery Strategy Expectations

- TDD `RED` para `GREEN`, governança nos dois repos, PR #22 com CI `2/2` GREEN, release `v6.1.0` e redeploy `dev`.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** implementar, validar em TDD/PySpark/CI, abrir PR #22, fazer merge após CI `2/2` GREEN, publicar `v6.1.0` e reimplantar `fabrica-dge-portal-dev`.
- **Bloqueado:** alterar `hml`/`prod` ou `docs/GENIE-PARITY-PROOF.json`.

## Maintainability Expectations

- Paridade exata de código, testes, docs e apresentações entre `fabrica-dge-if`, `fabrica-edd-converge` e `../apresentacoes/`.

## Acceptance Criteria

### AC01 — Mapeador Assistido Power Query M para Unity Catalog

Expected: `powerquery_uc_mapper.py` extrai `Databricks.Catalogs`, `Sql.Database` e fontes externas com `status: suggested_awaiting_confirmation` e integra no `pbi-migration-orchestrator.py`.

Sources: `docs/raw_notes/DEM-026-v610-pbi-evolution.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_v610_pbi_evolution.py`.

Evidence: Executed `tests/test_v610_pbi_evolution.py` (UC mapper, data binder clean + truncated/failed/NaN + mixed currency, DAX planner incl. PySpark 4.0.5 CTE verification) — passed (NODE-074 EVD-001).

### AC02 — Data Binder Validado (`dados.json` para HTML 4 Estilos e React TSX)

Expected: `data_binder.py` e `scripts/pbi-bind-data.py` geram `bound_dashboard.html`, `BoundDashboardData.ts` e `bind_report.json` a partir de `dados.json` ou saída do `dbx-sql-executor.py`, bloqueando truncamento, falhas e `NaN`/`Infinity`.

Sources: `docs/raw_notes/DEM-026-v610-pbi-evolution.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_v610_pbi_evolution.py`.

Evidence: Executed `tests/test_v610_pbi_evolution.py` (UC mapper, data binder clean + truncated/failed/NaN + mixed currency, DAX planner incl. PySpark 4.0.5 CTE verification) — passed (NODE-074 EVD-001).

### AC03 — Planejador Assistido de DAX Complexo (M:N, SUMX, RANKX) e Sincronia `v6.1.0`

Expected: `dax_assisted_planner.py` gera planos SQL revisáveis (`requires_human_approval: true`) sem alterar `pending`, com CTE de `SUMX` validado em PySpark local; blueprint, docs, Portal, decks `00`–`06` e `../apresentacoes/` sincronizados na `v6.1.0`.

Sources: `docs/raw_notes/DEM-026-v610-pbi-evolution.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_v610_pbi_evolution.py` + `tests/test_v600_mature_release.py` + `tests/test_docs_version_consistency.py`.

Evidence: Executed 50 targeted tests + `validate-factory-spec.py` (`6.1.0`) + `ruff` + Portal `--smoke` — all passed.

## Actual Change Surface

- `src/databricks_factory/powerbi/powerquery_uc_mapper.py`
- `src/databricks_factory/powerbi/dax_assisted_planner.py`
- `src/databricks_factory/powerbi/data_binder.py`
- `src/databricks_factory/powerbi/__init__.py`
- `scripts/pbi-bind-data.py`, `scripts/pbi-migration-orchestrator.py`, `scripts/setup-windows.ps1`
- `apps/factory_portal/public/index.html`, `apps/factory_portal/server/index.mjs`
- `docs/spec/factory-blueprint.yaml`, `README.md`, `docs/USER-PLAYBOOK.md`, `docs/OPERATIONAL_RUNBOOK.md`, `docs/RELEASE-v5.0-AUDIT.md`, `docs/architecture/`, `docs/reports/weekly/`
- `tests/test_v550_release_maturity.py`, `tests/test_v610_pbi_evolution.py`

## Delivery Retrospective

### Implementation Summary

Implemented assisted Power Query M to Unity Catalog source suggestions (`powerquery_uc_mapper.py`), validated `dados.json` / executor checkpoint binding into 4-theme interactive HTML + typed React TS (`data_binder.py` + `scripts/pbi-bind-data.py`), and human-reviewable SQL planning for blocked complex DAX patterns (`dax_assisted_planner.py`) integrated into `scripts/pbi-migration-orchestrator.py` and synchronized across `v6.1.0`.

### How It Works

`pbi-migration-orchestrator.py` automatically emits `uc_source_suggestions.json` (always `suggested_awaiting_confirmation`) and `dax_assisted_plans.json` (preserving `pending` with `requires_human_approval: true`), and when `--dados-json` (or `scripts/pbi-bind-data.py`) is provided, validates all rows against truncation, failure, and non-finite values before generating `bound_dashboard.html` and `BoundDashboardData.ts`.

### Autonomous Decisions

Used `_ensure_java_home()` in `tests/test_v610_pbi_evolution.py` to execute the generated `SUMX` 2-stage CTE directly on local PySpark 4.0.5 and prove numeric accuracy (`137.0 == 137.0`) rather than relying on SQL text checks alone.

### Drawbacks and Residual Risks

Complex arbitrary Power Query M functions with dynamic parameters still classify as `unknown` (`low` confidence) and require manual confirmation; `M:N` bridge views and `RANKX` tie rules remain explicitly approval-gated.

### Verification Summary

Verified `50 passed`, `validate_contract.py = VALID`, `dge validate`, `validate-dge-evidences.py --demands DEM-026 --rerun`, `test_privacy_sanitization.py`, `validate-factory-flow-gate.py`, and `gitleaks` with 0 violations.

## Knowledge Promotion

- Promoted `tests/test_v610_pbi_evolution.py` and `scripts/pbi-bind-data.py` into `docs/spec/factory-blueprint.yaml` (`6.1.0`) and CI gates.
