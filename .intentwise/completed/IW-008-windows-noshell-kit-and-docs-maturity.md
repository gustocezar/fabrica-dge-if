---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-009 Kit Windows Corporativo sem Shell (BaseContainer) e Sincronização de Maturidade v5.3.1
description: Add scripts/run-local-gates.ps1 with .tmp-last-run.log capture for corporate Windows environments where Copilot terminal sandbox fails on BaseContainer, update setup-windows.ps1 to v5.3.1, document the no-shell fallback in AGENTS.md and USER-PLAYBOOK.md, and fix stale waiver/test-count references.
tags: [intentwise, delivery, windows, powershell, copilot, docs, maturity]
timestamp: 2026-12-30T13:15:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Garantir que qualquer desenvolvedor em Windows corporativo bloqueado pela sandbox `BaseContainer` consiga operar todo o fluxo da fábrica com 1 script PowerShell (`scripts/run-local-gates.ps1` gravando `.tmp-last-run.log`), mantendo `setup-windows.ps1`, `AGENTS.md`, `USER-PLAYBOOK.md`, `README.md` e o status semanal 100% alinhados à `v5.3.1`.

## Outcome

O kit Windows sem shell está implementado, testado em TDD (`tests/test_windows_noshell_kit.py`), documentado em `AGENTS.md` e `docs/USER-PLAYBOOK.md`, sem referências defasadas (`v4.4.1`, `FLOW-WAIVER:` solto, contagens antigas) e com todos os gates locais e de CI verdes.

## Target Experience

```text
docs/raw_notes/DEM-009-windows-noshell-kit-and-docs-maturity.md
  -> .intentwise/ready/IW-008-windows-noshell-kit-and-docs-maturity.md (APPROVED)
  -> delivery-graph DEM-009 (REQ-033, NODE-030)
  -> TDD RED -> GREEN em tests/test_windows_noshell_kit.py + scripts/run-local-gates.ps1 + docs
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Agente no VS Code sem shell (`BaseContainer`) no Windows corporativo | `AGENTS.md` e `USER-PLAYBOOK.md` instruem o agente a editar arquivos e delegar execução ao usuário via `scripts/run-local-gates.ps1` com leitura de `.tmp-last-run.log` | Provado em `tests/test_windows_noshell_kit.py` |
| Execução de `scripts/setup-windows.ps1` e leitura de `USER-PLAYBOOK.md` / `README.md` | Banner exibe `v5.3.1` (sem `v4.4.1`), Playbook documenta `FLOW-WAIVER-FILE: docs/flow-waivers/<id>.yaml` e `README.md` traz contagens reais atuais | Provado em `tests/test_windows_noshell_kit.py` + `tests/test_docs_version_consistency.py` |

## Experience Rules

- Não criar tag `v5.3.1` enquanto pendem aceites independentes no EDD.
- Manter `.tmp-last-run.log` coberto por `*.log` no `.gitignore`.
- Todo commit carrega o ID completo `DEM-009`.

## Success Scenario

Teste TDD `tests/test_windows_noshell_kit.py` falha antes (RED) e passa após a entrega (GREEN), `NODE-030` fecha com evidência física reexecutável e CI passa 2/2 verde.

## Consequential Decisions

### D001 — Protocolo de arquivo `.tmp-last-run.log` para operação sem shell

Choice: Padronizar `scripts/run-local-gates.ps1` usando `Tee-Object` para gravar a saída completa em `.tmp-last-run.log` (ignorado pelo `.gitignore`), permitindo que o agente no VS Code leia o log diretamente do disco sem precisar de terminal.

Rationale: Elimina bloqueios causados por políticas GPO/Intune que impedem o `BaseContainer` no Windows corporativo sem exigir permissão de administrador.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-009-windows-noshell-kit-and-docs-maturity.md`.

Applicability: `scripts/run-local-gates.ps1`, `scripts/setup-windows.ps1`, `AGENTS.md`, `docs/USER-PLAYBOOK.md`.

## Constraints

- Não alterar `docs/GENIE-PARITY-PROOF.json`, não mover tags históricas e não consultar Databricks.

## Delivery Strategy Expectations

- TDD RED → GREEN, evidência física `NODE-030`, status semanal atualizado e PR validado no CI.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** registrar `DEM-009`, implementar `scripts/run-local-gates.ps1`, atualizar `setup-windows.ps1`, `AGENTS.md`, `USER-PLAYBOOK.md`, `README.md` e status semanal, abrir PR e mesclar após CI verde.
- **Bloqueado:** autoaceitar tarefas EDD, cortar tag `v5.3.1` ou consultar Databricks.

## Maintainability Expectations

- `scripts/run-local-gates.ps1` e `tests/test_windows_noshell_kit.py` mantêm paridade estrutural entre `fabrica-dge-if` e `fabrica-edd-converge`.

## Acceptance Criteria

### AC01 — Kit Windows sem shell (`BaseContainer`) e documentação sincronizada com `v5.3.1`

Expected: `scripts/run-local-gates.ps1` existe e grava `.tmp-last-run.log`; `scripts/setup-windows.ps1` está em `v5.3.1`; `AGENTS.md` e `docs/USER-PLAYBOOK.md` documentam o protocolo `BaseContainer` e `FLOW-WAIVER-FILE: docs/flow-waivers/<id>.yaml`; `README.md` reflete contagens reais atuais.

Sources: `docs/raw_notes/DEM-009-windows-noshell-kit-and-docs-maturity.md`.

Required evidence: L2

Planned verification: `tests/test_windows_noshell_kit.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-009/evidence/NODE-030/artifacts/EVD-001-command.json` (7 passed: Windows no-shell runner + setup v5.3.1 + AGENTS/Playbook fallback + README counts + privacy/MIT).

Result: PASS

## Actual Change Surface

- `scripts/run-local-gates.ps1`, `scripts/setup-windows.ps1`
- `AGENTS.md`, `docs/USER-PLAYBOOK.md`, `README.md`
- `tests/test_windows_noshell_kit.py`

## Delivery Retrospective

### Implementation Summary

Entregue o kit Windows corporativo sem shell (`scripts/run-local-gates.ps1` gravando `.tmp-last-run.log`), atualizado `scripts/setup-windows.ps1` para `v5.3.1`, documentado o protocolo `BaseContainer` em `AGENTS.md` e `docs/USER-PLAYBOOK.md`, corrigida a documentação de `FLOW-WAIVER-FILE:` e sincronizadas as contagens reais no `README.md`.

### How It Works

Em máquinas Windows onde GPO/Intune bloqueia o `BaseContainer` da sandbox do agente, o usuário executa `scripts/run-local-gates.ps1` no PowerShell integrado e o agente lê `.tmp-last-run.log` diretamente do disco.

### Autonomous Decisions

Mantivemos `.tmp-last-run.log` coberto por `*.log` no `.gitignore` e não cortamos a tag `v5.3.1` enquanto pendem aceites independentes no EDD.

### Drawbacks and Residual Risks

Execução em PowerShell real no Windows foi validada estaticamente e estruturalmente no Linux/macOS; validação em PowerShell corporativo fica a cargo do usuário.

### Verification Summary

`NODE-030` concluído (`30/30` nós `done`), `IW-008` `VALID` em `completed/`, `validate-factory-flow-gate.py` e `ruff` verdes.

## Knowledge Promotion

- Padronizar a troca de feedback entre terminal humano e agente sem shell via arquivo `.tmp-last-run.log` ignorado pelo Git.
