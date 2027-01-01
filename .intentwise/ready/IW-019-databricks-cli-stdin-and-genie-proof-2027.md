---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-020 Correção Databricks CLI stdin (--json @-) e Renovação Ao Vivo da Prova Genie (2027-01-01)
description: Fix Databricks CLI v1.x stdin flag (--json @-) in genie-parity-validator.py and dbx_sql_executor.py, add regression assertion, and renew docs/GENIE-PARITY-PROOF.json live against dbx-workshop.
tags: [intentwise, delivery, databricks-cli, genie, live-proof, bugfix]
timestamp: 2027-01-01T00:05:00Z
---

# Intentwise Delivery Contract

Status: APPROVED

## Intent

Corrigir o bug descoberto em execução ao vivo no Databricks CLI v1.31.0 (`--json -` → `--json @-`) em `scripts/genie-parity-validator.py` e `src/databricks_factory/powerbi/dbx_sql_executor.py` e renovar ao vivo `docs/GENIE-PARITY-PROOF.json` / `docs/GENIE-PARITY-PROOF.md` com dados reais do workspace `dbx-workshop`.

## Outcome

Ambos os executores SQL compatíveis com Databricks CLI v1.x (`--json @-`), prova da Genie renovada ao vivo em `2027-01-01` (válida por 7 dias, até `2027-01-08`, com IDs sensíveis auto-redigidos) e teste regressivo verde.

## Target Experience

```text
docs/raw_notes/DEM-020-databricks-cli-stdin-and-genie-proof-2027.md
  -> .intentwise/ready/IW-019-databricks-cli-stdin-and-genie-proof-2027.md (APPROVED)
  -> delivery-graph DEM-020 (REQ-062, NODE-059)
  -> Fix --json @- -> Live Genie --live -> PR #17 CI 2/2 GREEN
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| `dbx_sql_executor.py` ou `genie-parity-validator.py` envia SQL via stdin no Databricks CLI v1.x | Usa `--json @-` e retorna `SUCCEEDED` sem `WinError 206` nem erro de argumento | Provado em `tests/test_p0_3_dbx_sql_executor_resilient.py` + execução ao vivo `--live` |
| `genie-parity-validator.py --live` executa contra `dbx-workshop` | Atualiza `docs/GENIE-PARITY-PROOF.json` e `.md` com `ok: true`, IDs redigidos e `validated_at` em `2027-01-01` | Provado por `genie-parity-validator.py` offline exit 0 + `test_privacy_sanitization.py` |

## Experience Rules

- Nunca gravar IDs reais de `space_id`, `warehouse_id`, `conversation_id`, `message_id` ou `statement_id` em arquivos versionados.
- Nunca fabricar timestamps ou editar `docs/GENIE-PARITY-PROOF.json` manualmente — somente via `--live` real.

## Success Scenario

Bug `--json @-` corrigido, prova da Genie renovada ao vivo com sucesso (`ok: true`) e privacidade preservada nos dois repositórios.

## Consequential Decisions

### D001 — Trocar `--json -` por `--json @-` para compatibilidade oficial Databricks CLI v1.x

Choice: Usar `--json @-` em `scripts/genie-parity-validator.py` e `src/databricks_factory/powerbi/dbx_sql_executor.py`.

Rationale: `databricks api post --help` na v1.31.0 define explicitamente `@-` para leitura de JSON via stdin.

Evidence basis: live_verification

Sources: `docs/raw_notes/DEM-020-databricks-cli-stdin-and-genie-proof-2027.md`.

Applicability: `scripts/genie-parity-validator.py`, `src/databricks_factory/powerbi/dbx_sql_executor.py`, `tests/test_p0_3_dbx_sql_executor_resilient.py`, `docs/GENIE-PARITY-PROOF.json`, `docs/GENIE-PARITY-PROOF.md`.

## Constraints

- Preservar 100% da suíte `tests/test_privacy_sanitization.py` e `tests/test_item3_genie_parity_gate.py`.

## Delivery Strategy Expectations

- Fix cirúrgico + execução ao vivo `--live` + PR #17 nos dois repositórios.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** corrigir `--json @-`, rodar `--live` em `dbx-workshop` e atualizar prova da Genie nos dois repositórios.
- **Bloqueado:** publicar no Power BI ou expor IDs reais do workspace.

## Maintainability Expectations

- Paridade exata entre `fabrica-dge-if` e `fabrica-edd-converge`.

## Acceptance Criteria

### AC01 — `--json @-` corrigido e prova ao vivo da Genie renovada em `2027-01-01`

Expected: `dbx_sql_executor.py` e `genie-parity-validator.py` usam `--json @-`, `genie-parity-validator.py --live` termina com `ok: true` e `test_privacy_sanitization.py` passa sem vazamento de IDs.

Sources: `docs/raw_notes/DEM-020-databricks-cli-stdin-and-genie-proof-2027.md`.

Required evidence: L3

Planned verification: `tests/test_p0_3_dbx_sql_executor_resilient.py`.
