---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-020 Correção Databricks CLI stdin (--json @-) e Renovação Ao Vivo da Prova Genie (2027-01-01)
description: Fix Databricks CLI v1.x stdin flag (--json @-) in genie-parity-validator.py and dbx_sql_executor.py, add regression assertion, and renew docs/GENIE-PARITY-PROOF.json live against dbx-workshop.
tags: [intentwise, delivery, databricks-cli, genie, live-proof, bugfix]
timestamp: 2027-01-01T00:05:30Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Corrigir o bug descoberto em execução ao vivo no Databricks CLI v1.31.0 (`--json -` → `--json @-`) em `scripts/genie-parity-validator.py` e `src/databricks_factory/powerbi/dbx_sql_executor.py` e renovar ao vivo `docs/GENIE-PARITY-PROOF.json` / `docs/GENIE-PARITY-PROOF.md` com dados reais do workspace `dbx-workshop`.

## Outcome

Ambos os executores SQL compatíveis com Databricks CLI v1.x (`--json @-`), prova da Genie renovada ao vivo em `2027-01-01T00:04:54Z` (válida até `2027-01-08T00:04:54Z`, `9/9` comparações ao vivo + `127` locais, `diff_max=0.003878%`, IDs auto-redigidos) e suíte regressiva verde.

## Target Experience

```text
docs/raw_notes/DEM-020-databricks-cli-stdin-and-genie-proof-2027.md
  -> .intentwise/ready/IW-019-databricks-cli-stdin-and-genie-proof-2027.md (APPROVED)
  -> delivery-graph DEM-020 (REQ-062, NODE-059)
  -> Fix --json @- -> Live Genie --live (2027-01-01) -> PR #17 CI 2/2 GREEN
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| `dbx_sql_executor.py` ou `genie-parity-validator.py` envia SQL via stdin no Databricks CLI v1.x | Usa `--json @-` e retorna `SUCCEEDED` sem `WinError 206` nem erro de argumento | Provado em `tests/test_p0_3_dbx_sql_executor_resilient.py` + execução ao vivo `--live` |
| `genie-parity-validator.py --live` executa contra `dbx-workshop` | Atualiza `docs/GENIE-PARITY-PROOF.json` e `.md` com `ok: true`, IDs redigidos e `validated_at: 2027-01-01T00:04:54Z` | Provado por `genie-parity-validator.py` exit 0 + `test_privacy_sanitization.py` |

## Experience Rules

- Nunca gravar IDs reais de `space_id`, `warehouse_id`, `conversation_id`, `message_id` ou `statement_id` em arquivos versionados.
- Nunca fabricar timestamps ou editar `docs/GENIE-PARITY-PROOF.json` manualmente — somente via `--live` real.

## Success Scenario

Bug `--json @-` corrigido, prova da Genie renovada ao vivo com sucesso (`ok: true`, `2027-01-01`) e privacidade preservada nos dois repositórios.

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

Observed evidence: L3

Evidence: `delivery-graph/demands/DEM-020/evidence/NODE-059/evidence.json` + execução ao vivo `genie-parity-validator.py --live --profile dbx-workshop` (`ok: true`, `validated_at: 2027-01-01T00:04:54Z`, `9/9` live + `127` local, `discrepancies: []`).

Result: PASS

## Actual Change Surface

- `scripts/genie-parity-validator.py`: corrige `"--json", "@-"` para compatibilidade Databricks CLI v1.x.
- `src/databricks_factory/powerbi/dbx_sql_executor.py`: corrige `"--json", "@-"` para transporte SQL via stdin no Databricks CLI v1.x.
- `tests/test_p0_3_dbx_sql_executor_resilient.py`: valida explicitamente `["--json", "@-"]`.
- `docs/GENIE-PARITY-PROOF.json` e `docs/GENIE-PARITY-PROOF.md`: renovados ao vivo em `2027-01-01T00:04:54Z` (válidos até `2027-01-08T00:04:54Z`) com IDs sensíveis auto-redigidos.

## Delivery Retrospective

### Implementation Summary

Corrigido o bug `--json -` → `--json @-` descoberto ao vivo com Databricks CLI `v1.31.0` e renovada a prova 5 pontas da Genie contra o workspace `dbx-workshop` logo após a normalização da cota em `2027-01-01T00:00Z`.

### How It Works

`databricks api post /api/2.0/sql/statements --json @-` lê o payload JSON completo via stdin evitando `WinError 206` no Windows e atendendo ao contrato oficial do CLI v1.x.

### Autonomous Decisions

Estendida a correção também para `src/databricks_factory/powerbi/dbx_sql_executor.py` para evitar o mesmo erro durante migrações Power BI no Windows corporativo.

### Drawbacks and Residual Risks

A prova da Genie expira a cada 7 dias (próximo vencimento: `2027-01-08T00:04:54Z`).

### Verification Summary

- Execução ao vivo `genie-parity-validator.py --live`: `ok: true`, `9/9` comparações Genie (`diff_max=0.003878%`), `live_gold_vs_static_copy.matches_static_copy: true`.
- `pytest -q tests/test_p0_3_dbx_sql_executor_resilient.py tests/test_item3_genie_parity_gate.py tests/test_privacy_sanitization.py`: PASS.

## Knowledge Promotion

- **Padrão reutilizável:** Em Databricks CLI v1.x, stdin JSON em `databricks api post` usa sempre `--json @-` (nunca `--json -`).
