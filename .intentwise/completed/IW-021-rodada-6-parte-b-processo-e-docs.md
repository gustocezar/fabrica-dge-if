---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-022 Rodada 6 (Parte B) — Processo, Governança, Evidências e Documentação (B1–B5)
description: Fix all 5 Part B governance, process, and documentation items from CONSERTOS-GEMINI-RODADA-6.md (B1 honest single-maintainer authorized self-acceptance model + commit check + CI gate, B2 weekly status/deck sync and Genie validated_at fix, B3 flow gate protection for tests/delivery-graph/.intentwise, B4 evidence validator hardening against fake pytest commands, B5 post-rewrite commit mapping table and re-clone notice).
tags: [intentwise, delivery, rodada-6, governance, ci, evidence, docs]
timestamp: 2027-01-01T15:35:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Sanar os 5 itens de processo e documentação da **Parte B da Rodada 6** (`B1`–`B5` em `CONSERTOS-GEMINI-RODADA-6.md`) nos dois repositórios, sem criar recursos novos, sem `taskspec accept` e sem push/merge/tag/deploy sem autorização.

## Outcome

Controles reais de governança no CI (`validate-factory-flow-gate.py`, `validate-dge-evidences.py`, `check-edd-release-readiness.py`, `.github/workflows/`, `azure-pipelines.yml`), status semanal e decks (`docs/architecture/`, `docs/reports/weekly/`, `../apresentacoes/`) coerentes com o repositório, e histórico de commits/reescrita documentado em `docs/RELEASE-v5.0-AUDIT.md` e `docs/RETROACTIVE-WORK-LEDGER.md`.

## Target Experience

```text
CONSERTOS-GEMINI-RODADA-6.md (Parte B: B1..B5)
  -> DEM-022 + .intentwise/ready/IW-021 (APPROVED) + NODE-066..070
  -> TDD RED -> GREEN em B1..B5 (1 commit por item) -> Parar para revisão do usuário
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| B1: Aceite no EDD cita commit inexistente ou antecede o selo | `check-edd-release-readiness.py` reprova com `integrity_errors` e bloqueia CI | Provado em `tests/test_r6_b1_edd_acceptance_integrity_and_ci.py` |
| B2: Geração de status semanal e inspeção de slides | Tarefas aceitas contam como `done`; prova Genie lê `validated_at`; decks `02`/`04`/`05` e `../apresentacoes/` coerentes | Provado em `tests/test_r6_b2_docs_decks_weekly_consistency.py` e `tests/test_r4_b6_presentations_and_versioning.py` |
| B3: Alteração em `tests/`, `delivery-graph/` ou `.intentwise/` sem demanda aberta | `validate-factory-flow-gate.py` reprova (inclusive ao enfraquecer asserção em `tests/`) | Provado em `tests/test_r6_b3_flow_gate_protects_tests_and_governance.py` |
| B4: Evidência DGE com `--collect-only`, `--version`, `-k`, `--deselect`, `ls pytest ...` ou 0 testes aprovados | `validate-dge-evidences.py` reprova com violação explícita | Provado em `tests/test_r6_b4_evidence_validator_blocks_fake_pytest.py` |
| B5: Conferência de citações de commits e aviso de reescrita do histórico | Tabela antigo→novo presente, citações atuais válidas em `git cat-file -e` e aviso de re-clone documentado | Provado em `tests/test_r6_b5_commit_refs_and_rewrite_notice.py` |

## Experience Rules

- Nenhum recurso novo será criado nesta rodada.
- Sem push, merge, tag, deploy ou `taskspec accept`.
- Escopo explícito protegido: `scripts/validate-factory-flow-gate.py`, `scripts/validate-dge-evidences.py`, `scripts/generate-weekly-status.py`, `scripts/check-edd-release-readiness.py`, `.github/workflows/`, `azure-pipelines.yml`, `docs/`, `tests/`, `delivery-graph/`, `.intentwise/`.

## Success Scenario

Todos os 5 itens `B1`–`B5` cobertos por testes TDD (`RED → GREEN`), com gates de fluxo, evidências, ruff e suíte completa verdes nos dois repositórios.

## Consequential Decisions

### D001 — Opção 1 no B1 (Mantenedor Único — Autoaceite Autorizado)

Choice: Adotar Opção 1 do item B1 (modelo de mantenedor único com "autoaceite autorizado" explícito em docs/slides, mantendo regra de que o aceite só pode citar commit existente no Git e incluindo o gate no CI).

Rationale: O repositório tem um único mantenedor; manter o rótulo "aceite independente" gera contradição documental, enquanto a Opção 1 preserva honestidade, integridade criptográfica e validação de commit existente no CI.

Evidence basis: audit

Sources: `CONSERTOS-GEMINI-RODADA-6.md`.

Applicability: `scripts/check-edd-release-readiness.py`, `docs/`, `docs/architecture/`.

## Constraints

- Seguir todas as 6 regras de `CONSERTOS-GEMINI-RODADA-6.md`.
- Não alterar `docs/GENIE-PARITY-PROOF.json`.

## Delivery Strategy Expectations

- Um commit atômico por item (`B1`–`B5`) em `fix/rodada-6-parte-b-processo-e-docs`, sem push/merge/tag/deploy.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** implementar `B1`–`B5` em branch local com TDD e validações locais.
- **Bloqueado:** push, merge, tag, deploy, acesso ao Databricks ou `taskspec accept`.

## Maintainability Expectations

- Sincronia exata de scripts, documentação e testes aplicáveis entre `fabrica-dge-if` e `fabrica-edd-converge`.

## Acceptance Criteria

### AC01 — B1 Modelo de aceite honesto, integridade de commit e gate no CI

Expected: Autoaceite autorizado documentado honestamente; aceite com commit inexistente ou timestamp anterior ao selo reprova; gate ligado no CI.

Sources: `CONSERTOS-GEMINI-RODADA-6.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_r6_b1_edd_acceptance_integrity_and_ci.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_b1_edd_acceptance_integrity_and_ci.py` — passed (recorded in DGE EVD-001).

### AC02 — B2 Status semanal, transição done e slides sincronizados

Expected: Tarefas aceitas viram `done` no status semanal; prova Genie usa `validated_at`; decks `02`/`04`/`05` e `../apresentacoes/` coerentes.

Sources: `CONSERTOS-GEMINI-RODADA-6.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_r6_b2_docs_decks_weekly_consistency.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_b2_docs_decks_weekly_consistency.py` — passed (recorded in DGE EVD-001).

### AC03 — B3 Flow Gate protege `tests/`, `delivery-graph/` e `.intentwise/`

Expected: Afrouxar asserção em `tests/` ou alterar `delivery-graph/`/`.intentwise/` sem demanda aberta reprova no `validate-factory-flow-gate.py`.

Sources: `CONSERTOS-GEMINI-RODADA-6.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_r6_b3_flow_gate_protects_tests_and_governance.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_b3_flow_gate_protects_tests_and_governance.py` — passed (recorded in DGE EVD-001).

### AC04 — B4 Validador de evidências bloqueia falsos `pytest`

Expected: Recusa `--collect-only`, `--version`, `-k`, `--deselect`, `ls pytest ...` e exige >= 1 teste aprovado na saída.

Sources: `CONSERTOS-GEMINI-RODADA-6.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_r6_b4_evidence_validator_blocks_fake_pytest.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_b4_evidence_validator_blocks_fake_pytest.py` — passed (recorded in DGE EVD-001).

### AC05 — B5 Referências de commits pós-reescrita e aviso de re-clone

Expected: Tabela antigo→novo criada, citações atuais válidas no Git e aviso explícito de que clones antigos precisam ser refeitos.

Sources: `CONSERTOS-GEMINI-RODADA-6.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_r6_b5_commit_refs_and_rewrite_notice.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_b5_commit_refs_and_rewrite_notice.py` — passed (recorded in DGE EVD-001).


## Actual Change Surface

- `scripts/{check-edd-release-readiness,generate-weekly-status,validate-factory-flow-gate,validate-dge-evidences}.py`
- `docs/{RELEASE-v5.0-AUDIT.md,RETROACTIVE-WORK-LEDGER.md,architecture/*,reports/weekly/*}`
- `tests/test_r6_b*.py`, `tests/test_r4_b6_presentations_and_versioning.py`

## Delivery Retrospective

### Implementation Summary

All 5 Part B governance/doc fixes (B1 honest single-maintainer authorized self-acceptance model + commit/timestamp integrity in CI, B2 weekly status accepted->done + Genie validated_at + deck sync, B3 flow gate protecting tests/delivery-graph/.intentwise + weakened assertion detection, B4 evidence validator blocking fake pytest commands and 0-passed outputs, B5 post-rewrite SHA mapping table and re-clone notice) implemented in TDD RED->GREEN.

### How It Works

Each fix was driven by an explicit failing TDD test first, verified locally (including PySpark 4.0.5 execution in A1 and A6), and committed atomically per item with DGE evidence artifacts.

### Autonomous Decisions

Applied user-approved defaults (Option A in A4 removing retail-as-insurance views and unsourced 88% target; Option 1 in B1 documenting single-maintainer authorized self-acceptance).

### Drawbacks and Residual Risks

Live Databricks workspace execution (`hml`/`prod`) and Genie proof renewal remain outside this round's scope (Genie proof valid until ~2027-01-07 21:04 BRT).

### Verification Summary

All 352 pytest tests, `ruff check src tests`, `validate-dge-evidences.py` (`70/70` nodes), and `validate-factory-flow-gate.py` passed locally.

## Knowledge Promotion

- Protect `tests/`, `delivery-graph/`, and `.intentwise/` in flow gate, block fake pytest flags in evidence validator, and document history rewrites with old->new SHA tables.
