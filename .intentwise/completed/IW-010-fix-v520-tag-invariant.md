---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-011 Invariante Comportamental da Tag v5.2.0 pós-git-filter-repo
description: Replace pre-rewrite SHA prefix assertion in tests/test_r4_b6_presentations_and_versioning.py with behavioral verification of tag v5.2.0 so CI stays green after authorized git history sanitization.
tags: [intentwise, delivery, tests, versioning, git-filter-repo]
timestamp: 2026-12-31T17:00:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Garantir que `tests/test_r4_b6_presentations_and_versioning.py` valide o invariante real de imutabilidade da tag `v5.2.0` (conteúdo `spec_version: "5.2.0"`, ancestral estrito de `HEAD`, `v5.2.0 != HEAD`) em vez de prefixos de SHA anteriores à sanitização de histórico `git filter-repo`.

## Outcome

O CI na `main` passa 2/2 verde nos dois repositórios após a higienização do histórico Git, mantendo verificação rigorosa de que `v5.2.0` nunca foi movida para `5.3.x`.

## Target Experience

```text
docs/raw_notes/DEM-011-fix-v520-tag-invariant.md
  -> .intentwise/ready/IW-010-fix-v520-tag-invariant.md (APPROVED)
  -> delivery-graph DEM-011 (REQ-035, NODE-032)
  -> PR #8 CI 2/2 GREEN -> main + tag v5.3.1
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Execução de `tests/test_r4_b6_presentations_and_versioning.py` após `git filter-repo` | Verifica `git show v5.2.0:docs/spec/factory-blueprint.yaml` == `5.2.0`, `v5.2.0` ancestral de `HEAD` e `v5.2.0 != HEAD` | Provado em `NODE-032` + CI 2/2 |

## Experience Rules

- Não enfraquecer a proteção contra movimentação da tag `v5.2.0`.
- Todo commit carrega `DEM-011`.

## Success Scenario

`pytest`, `validate-dge-evidences.py --rerun`, `validate-factory-flow-gate.py` e GitHub Actions 2/2 verdes na `main`.

## Consequential Decisions

### D001 — Verificação comportamental de `v5.2.0` via `git show` + `merge-base`

Choice: Verificar `spec_version == "5.2.0"` dentro do objeto `v5.2.0` e ancestralidade estrita em relação a `HEAD`.

Rationale: Independe de hashes reescritos por `git filter-repo` enquanto reprova imediatamente se alguém mover `v5.2.0` para um commit `5.3.x`.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-011-fix-v520-tag-invariant.md`.

Applicability: `tests/test_r4_b6_presentations_and_versioning.py`.

## Constraints

- Zero vazamento de credenciais ou caminhos locais.

## Delivery Strategy Expectations

- PR #8 com CI 2/2 verde e atualização da tag `v5.3.1`.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** corrigir o teste, registrar evidência `NODE-032`, abrir PR #8, mesclar após CI 2/2 e atualizar tag `v5.3.1`.
- **Bloqueado:** enfraquecer gates de privacidade ou fluxo.

## Maintainability Expectations

- Paridade exata de `tests/test_r4_b6_presentations_and_versioning.py` nos dois repositórios.

## Acceptance Criteria

### AC01 — Teste `test_r4_b6_presentations_and_versioning.py` verde após sanitização de histórico

Expected: `pytest tests/test_r4_b6_presentations_and_versioning.py` e `validate-dge-evidences.py --rerun` passam com exit 0.

Sources: `docs/raw_notes/DEM-011-fix-v520-tag-invariant.md`.

Required evidence: L2

Planned verification: `tests/test_r4_b6_presentations_and_versioning.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-011/evidence/NODE-032/artifacts/EVD-001-command.json` (3 passed).

Result: PASS

## Actual Change Surface

- `tests/test_r4_b6_presentations_and_versioning.py`

## Delivery Retrospective

### Implementation Summary

Substituída a asserção de prefixo de SHA pré-`git filter-repo` pela verificação comportamental da tag `v5.2.0` (`spec_version < 5.3`, ancestral estrito e diferente de `HEAD`).

### How It Works

`test_b6_spec_version_bumped_to_5_3_0_without_moving_v5_2_0_tag` valida o objeto Git da tag `v5.2.0` independentemente de reescrita de histórico.

### Autonomous Decisions

Mantida paridade exata do teste nos dois repositórios.

### Drawbacks and Residual Risks

Nenhum risco residual identificado.

### Verification Summary

`NODE-032` concluído (`32/32` nós `done`), `IW-010` `VALID` em `completed/`, `validate-factory-flow-gate.py` e `ruff` verdes.

## Knowledge Promotion

- Testes de imutabilidade de tags devem validar conteúdo e ancestralidade via `git show` / `git merge-base` em vez de prefixos de SHA literais.
