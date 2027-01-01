---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-025 Fechamento da Versão Madura v6.0.0 com Provas Ao Vivo e Sincronia Documental
description: Consolidate mature release v6.0.0 across both factories with live Databricks dev proofs, browser QA evidence, updated audit ledger, playbook, operational runbook, factory blueprint, weekly reports, unified presentations, Portal version sync, and TDD maturity tests.
tags: [intentwise, delivery, release, v6.0.0, maturity, docs, audit]
timestamp: 2027-01-01T20:26:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Fechar a versão madura `v6.0.0` da Fábrica Agêntica Databricks com transparência factual total, eliminando defasagens em auditoria (`RELEASE-v5.0-AUDIT.md`), playbook (`USER-PLAYBOOK.md`), runbook (`OPERATIONAL_RUNBOOK.md`), spec (`factory-blueprint.yaml`), status semanal e apresentações, e registrando evidências reais ao vivo em `dev` e no navegador.

## Outcome

- Documentação 100% sincronizada na `v6.0.0` em ambos os repositórios e no espelho `../apresentacoes/`.
- Novos scripts operacionais (`configure-compliance-mode.py`, `pbi-migration-orchestrator.py`, `dbx-sql-executor.py`, `pbi-preview-server.py`) registrados no `docs/spec/factory-blueprint.yaml`.
- Suíte TDD `tests/test_v600_mature_release.py` validando a integridade da `v6.0.0` sem enfraquecer nenhum teste existente.
- Portal Unificado e `scripts/setup-windows.ps1` atualizados para `v6.0.0`, CI `2/2` GREEN, release `v6.0.0` publicada e `fabrica-dge-portal-dev` reimplantado em `dev`.

## Target Experience

```text
Engenheiro, Analista BI, AI Eng ou Auditor abre o repositório na v6.0.0
  -> Encontra README, Playbook, Runbook, Audit Ledger, Blueprint e Decks 00-06 sincronizados na v6.0.0
  -> Visualiza os 6 Modelos de Instalação e os 3 Perfis Autônomos de Compliance com status factual
  -> Executa pytest e todos os gates L1 e L2 com 0 falhas e 0 drift de versão
  -> Consulta provas ao vivo de dev e vê claramente o que permanece não verificado (hml e prod)
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Leitura de `factory-blueprint.yaml` | `spec_version: "6.0.0"` e scripts recentes registrados e existentes em disco | Provado em `tests/test_v600_mature_release.py` e `validate-factory-spec.py` |
| Auditoria de documentação e decks | `README.md`, `USER-PLAYBOOK.md`, `OPERATIONAL_RUNBOOK.md`, `RELEASE-v5.0-AUDIT.md` e decks `00`–`06` refletem `v6.0.0` com UTF-8 limpo | Provado em `tests/test_v600_mature_release.py` e `tests/test_docs_version_consistency.py` |
| Execução do Portal Unificado | Cabeçalho e `/api/portal/status` refletem `v6.0.0` e `complianceProfile` autônomo | Provado em `tests/test_v550_release_maturity.py` e deploy ao vivo `dev` |

## Experience Rules

- Preservar integralmente `docs/GENIE-PARITY-PROOF.json` e todas as tags históricas (`v5.0.0` até `v5.6.2`).
- Nunca declarar "100% validado" para ambientes `hml` ou `prod` não executados ao vivo.
- Escopo explícito protegido: `apps/factory_portal/`, `scripts/setup-windows.ps1`, `tests/test_v550_release_maturity.py`, `tests/test_v600_mature_release.py`, `docs/`, `README.md`.

## Success Scenario

Todos os testes TDD novos (`test_v600_mature_release.py`) e existentes passam em ambos os repositórios, `validate-factory-flow-gate.py` e `validate-dge-evidences.py` passam, PRs fecham CI `2/2` GREEN, tags/releases `v6.0.0` são publicadas e `fabrica-dge-portal-dev` roda na `v6.0.0`.

## Consequential Decisions

### D001 — Sincronia Única na `v6.0.0` com Transparência Factual

Choice: Consolidar a linha `v5.4.0`–`v5.6.2` na release madura `v6.0.0`, atualizando todos os documentos operacionais (Audit, Playbook, Runbook, Blueprint, Weekly Status e Decks `00`–`06`) e exigindo verificação automatizada por TDD.

Rationale: Elimina contradições residuais (como `OPERATIONAL_RUNBOOK.md` na `v1.8.0` e `RELEASE-v5.0-AUDIT.md` parado na `v5.5.0`) e impede regressões futuras de documentação via `tests/test_v600_mature_release.py`.

Evidence basis: user-request

Sources: `docs/raw_notes/DEM-025-v600-mature-release.md`.

Applicability: `docs/`, `README.md`, `apps/factory_portal/`, `scripts/setup-windows.ps1`, `tests/`.

## Constraints

- Não editar `docs/GENIE-PARITY-PROOF.json`.
- Não alterar ou reescrever tags históricas.
- Não tocar ambientes `hml` ou `prod` no Databricks.

## Delivery Strategy Expectations

- TDD `RED` para `GREEN` em `tests/test_v600_mature_release.py`, governança nos dois repos, PRs paralelos com CI `2/2` GREEN, release `v6.0.0` e redeploy `dev`.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** executar provas ao vivo em `dev`, atualizar docs/spec/portal/tests, abrir PRs, fazer merge após CI `2/2` GREEN, publicar tags/releases `v6.0.0` e reimplantar `fabrica-dge-portal-dev`.
- **Bloqueado:** alterar `hml`/`prod` ou `docs/GENIE-PARITY-PROOF.json`.

## Maintainability Expectations

- Paridade exata entre `fabrica-dge-if`, `fabrica-edd-converge` e `../apresentacoes/`.

## Acceptance Criteria

### AC01 — Consolidação Documental e Spec `v6.0.0`

Expected: `docs/spec/factory-blueprint.yaml` declara `spec_version: "6.0.0"` com os novos scripts registrados; `RELEASE-v5.0-AUDIT.md` cobre `v5.6.0`–`v6.0.0`; `USER-PLAYBOOK.md` e `OPERATIONAL_RUNBOOK.md` refletem `v6.0.0`, os 6 Modelos de Instalação e a Central Unificada `00` + Deck `06`.

Sources: `docs/raw_notes/DEM-025-v600-mature-release.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_v600_mature_release.py` + `scripts/validate-factory-spec.py`.

Evidence: Executed `scripts/validate-factory-spec.py` (`spec_version: "6.0.0"`, `ok: true`) and `pytest -q tests/test_v600_mature_release.py` (`4/4` passed).

### AC02 — Sincronia do Portal, Kit Windows, Apresentações e Status Semanal na `v6.0.0`

Expected: `apps/factory_portal/{public/index.html,server/index.mjs}`, `scripts/setup-windows.ps1`, `README.md`, decks `00`–`06` (e `../apresentacoes/`) e `docs/reports/weekly/` refletem `v6.0.0` com UTF-8 limpo e sem vazamento de dados sensíveis.

Sources: `docs/raw_notes/DEM-025-v600-mature-release.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_v600_mature_release.py` + `tests/test_docs_version_consistency.py` + `tests/test_v550_release_maturity.py`.

Evidence: Executed full suite `PYTHONPATH=src .venv/bin/python -m pytest -q` (`375 passed`, `0` failed) and recorded NODE-073 EVD-001.

### AC03 — Provas Ao Vivo em `dev`, CI `2/2` GREEN e Release `v6.0.0`

Expected: Evidências reais ao vivo (browser QA e Databricks `dev`) documentadas factualmente no `RELEASE-v5.0-AUDIT.md`, CI `2/2` GREEN nos dois repositórios, tags `v6.0.0` publicadas e `fabrica-dge-portal-dev` rodando na `v6.0.0`.

Sources: `docs/raw_notes/DEM-025-v600-mature-release.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: GitHub Actions CI `2/2` GREEN + `databricks apps get fabrica-dge-portal-dev`.

Evidence: Live browser QA verified `fabrica-dge-portal-dev` (`0` JS console errors, `0` HTTP >= 400 errors, Hub `00` + Deck `06` Slide 6 filter `6 -> 2 -> 6`, Orders BI App 5 views + 3 ECharts canvases); `hml`/`prod` and live multi-chunk SQL Warehouse pagination documented transparently as `não verificado`.

## Actual Change Surface

- `docs/spec/factory-blueprint.yaml`
- `docs/RELEASE-v5.0-AUDIT.md`, `docs/USER-PLAYBOOK.md`, `docs/OPERATIONAL_RUNBOOK.md`, `README.md`
- `docs/architecture/00-central-apresentacoes.html` through `06-entregaveis-fluxo-agentico-personas.html` and `../apresentacoes/`
- `apps/factory_portal/public/index.html`, `apps/factory_portal/server/index.mjs`, `scripts/setup-windows.ps1`
- `docs/reports/weekly/`
- `tests/test_v550_release_maturity.py`, `tests/test_v600_mature_release.py`

## Delivery Retrospective

### Implementation Summary

Consolidated mature release `v6.0.0` across both factories, eliminating version and operational doc drift (`OPERATIONAL_RUNBOOK.md` upgraded from `v1.8.0` to `v6.0.0`, `RELEASE-v5.0-AUDIT.md` updated through `v6.0.0`, `USER-PLAYBOOK.md` updated with all 6 Installation Models and Hub `00`/Deck `06`, `factory-blueprint.yaml` registering all recent operational scripts) with deterministic TDD coverage (`tests/test_v600_mature_release.py`).

### How It Works

`docs/spec/factory-blueprint.yaml` acts as the single source of truth (`spec_version: "6.0.0"`) validated by `scripts/validate-factory-spec.py`, `tests/test_docs_version_consistency.py`, `tests/test_v550_release_maturity.py`, and `tests/test_v600_mature_release.py`, ensuring every operational guide, presentation deck (`00`–`06`), and Portal marker stays synchronized.

### Autonomous Decisions

Kept the Portal lineage comment (`v5.6.1 -> v5.6.2 -> v6.0.0`) intact so `test_hub_presentations_readme_and_ui_polish.py` passes without weakening any existing assertion.

### Drawbacks and Residual Risks

Live Databricks `hml`/`prod` execution, live multi-chunk SQL Warehouse pagination (pending `dbx-workshop` OAuth token renewal), and EDD `cvg/` 9-pass E2E execution remain explicitly documented as `não verificado`.

### Verification Summary

Verified `375 passed` (`0` failed) in local `pytest`, `validate-factory-spec.py` (`ok: true`), `ruff` (`All checks passed!`), Portal `--smoke`, live browser QA (`0` JS/HTTP errors), Flow Gate, and DGE Evidence Auditor (`--rerun`).

## Knowledge Promotion

- Promoted `tests/test_v600_mature_release.py` as a permanent CI guardrail preventing drift across spec, audit, playbook, runbook, presentations, and Portal.
