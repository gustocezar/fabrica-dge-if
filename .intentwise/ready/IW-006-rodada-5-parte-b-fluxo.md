---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-007 Rodada 5 Parte B — Fluxo CI Real, Evidências Estritas, Inventário Portal em STATE_DIR e Apresentações com Objetivo/Intenção/Ganho
description: Close Rodada 5 Parte B (B1, B4, B5, B6) hardening flow gate, DGE evidence auditor, Portal STATE_DIR inventory persistence, and honest presentations enriched with module objectives, intent, and business value.
tags: [intentwise, delivery, ci, governance, portal, presentations, rodada-5]
timestamp: 2026-12-28T12:40:00Z
---

# Intentwise Delivery Contract

Status: APPROVED

## Intent

Fechar os itens de governança, fluxo, Portal cloud e apresentações da **Rodada 5 — Parte B (`B1`, `B4`, `B5`, `B6`)** e atender à solicitação do usuário de enriquecer as apresentações executivas e técnicas com **objetivo, intenção e ganho de negócio** de cada módulo e passo do framework, mantendo rigor factual absoluto (sem exageros).

## Outcome

O gate de fluxo bloqueia demandas encerradas, escopo fora do declarado, commits sem ID, `git diff` quebrado, caminhos críticos (`scripts/`, `databricks.yml`, `.github/`, `bi/`) e exceções informais; o auditor de evidências bloqueia `python3 -c 'print("pytest ...")'` e reexecuta todas as demandas não legadas no CI; o Portal persiste `.intake-inventory.json` em `STATE_DIR` entre deploys; e as apresentações corrigem todos os exageros de B6 enquanto vendem o valor real de cada módulo/passo.

## Target Experience

```text
docs/raw_notes/DEM-007-rodada-5-parte-b-fluxo-e-apresentacoes.md
  -> .intentwise/ready/IW-006-rodada-5-parte-b-fluxo.md (APPROVED)
  -> delivery-graph DEM-007 (REQ-028..031, NODE-025..028)
  -> TDD RED -> GREEN em validate-factory-flow-gate.py, validate-dge-evidences.py, ci-dge-if.yml, intake-inventory.py, portal e decks
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Mudança citando `DEM-001` já concluída, base SHA inexistente, path em `scripts/`/`bi/`/`.github/`/`databricks.yml` ou `FLOW-WAIVER:` solto (B1) | `validate-factory-flow-gate.py` reprova com código `1` | Provado em `tests/test_r5_b1_flow_gate_hardening.py` |
| Evidência com `python3 -c 'print("pytest tests/test_x.py")'` (B4) | `validate-dge-evidences.py` reprova com código `1`; CI reexecuta todas as demandas não legadas | Provado em `tests/test_r5_b4_dge_evidence_strict_command.py` |
| Novo deploy do Portal mantendo `STATE_DIR` (B5) | Notas marcadas antes do redeploy seguem `UNCHANGED` porque `.intake-inventory.json` fica em `STATE_DIR` | Provado em `tests/test_r5_b5_portal_intake_inventory_state_dir.py` |
| Inspeção dos Decks 05, 04 e 01/03 (B6 + venda de valor) | Zero frases exageradas; cada módulo/passo expõe Objetivo, Intenção e Ganho; `apresentacoes/` sincronizado | Provado em `tests/test_r5_b6_presentations_honest_and_value.py` |

## Experience Rules

- Nunca enfraquecer gates nem editar `docs/GENIE-PARITY-PROOF.json`.
- Todo commit carrega o ID completo `DEM-007`.
- Atualizar Git (`push`/PR/`merge`) após CI local/remoto verde, sem criar tag `v5.3.1` enquanto houver pendência de aceite crítico no EDD.

## Success Scenario

Todos os itens (`B1`, `B4`, `B5`, `B6`) provados em TDD (RED → GREEN), `NODE-025..028` concluídos com evidências físicas reexecutáveis no CI e suíte completa + CI do GitHub Actions verdes.

## Consequential Decisions

### D001 — Substituir `FLOW-WAIVER:` solto por arquivo estruturado (B1)

Choice: Exigir `FLOW-WAIVER-FILE: docs/flow-waivers/<id>.yaml` contendo `reason`, `owner`, `files` e `expires_on` (não vencido), rejeitando `FLOW-WAIVER:` informal em mensagem de commit.

Rationale: Garante rastreabilidade, escopo explícito e prazo de regularização para exceções emergenciais.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-007-rodada-5-parte-b-fluxo-e-apresentacoes.md`.

Applicability: `scripts/validate-factory-flow-gate.py` e CI.

## Constraints

- `docs/GENIE-PARITY-PROOF.json` intacto (`diff = 0`).
- Manter `v5.2.0` e `v5.3.0` imutáveis; não consultar o Databricks nesta etapa.

## Delivery Strategy Expectations

- Um commit por item (`B1`, `B4`, `B5`, `B6`) com ID completo `DEM-007` após provar falha RED.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: DEFERRED

## Agent Autonomy

- **Permitido:** registrar `DEM-007`, implementar `B1`, `B4`, `B5`, `B6` em TDD, atualizar apresentações, abrir PR, validar CI e mesclar na `main` conforme autorização do usuário.
- **Bloqueado:** editar `docs/GENIE-PARITY-PROOF.json`, mover tags antigas ou consultar Databricks sem necessidade.

## Maintainability Expectations

- `validate-factory-flow-gate.py`, `validate-dge-evidences.py` e `intake-inventory.py` mantêm paridade de implementação entre `fabrica-dge-if` e `fabrica-edd-converge`.

## Acceptance Criteria

### AC01 — Gate de fluxo endurecido contra bypass (B1)

Expected: Reprova demanda já concluída no `base_ref`, commit sem ID em análise por commit, `git diff` quebrado, alteração sem ID em `scripts/`/`databricks.yml`/`.github/`/`bi/` e `FLOW-WAIVER:` solto sem arquivo estruturado válido.

Sources: `docs/raw_notes/DEM-007-rodada-5-parte-b-fluxo-e-apresentacoes.md`.

Required evidence: L2

Planned verification: `tests/test_r5_b1_flow_gate_hardening.py`.

Observed evidence: NONE

Result: UNPROVEN

### AC02 — Auditor de evidências DGE sem bypass por `python3 -c` e CI dinâmico (B4)

Expected: `validate-dge-evidences.py` reprova `python3 -c 'print("pytest tests/test_x.py")'` e `ci-dge-if.yml` reexecuta todas as demandas não legadas automaticamente.

Sources: `docs/raw_notes/DEM-007-rodada-5-parte-b-fluxo-e-apresentacoes.md`.

Required evidence: L2

Planned verification: `tests/test_r5_b4_dge_evidence_strict_command.py`.

Observed evidence: NONE

Result: UNPROVEN

### AC03 — Inventário de notas do Portal persistido em `STATE_DIR` (B5)

Expected: `intake-inventory.py --inventory-file` grava e lê `.intake-inventory.json` em `STATE_DIR`, sobrevivendo a redeploy do pacote do Portal.

Sources: `docs/raw_notes/DEM-007-rodada-5-parte-b-fluxo-e-apresentacoes.md`.

Required evidence: L2

Planned verification: `tests/test_r5_b5_portal_intake_inventory_state_dir.py`.

Observed evidence: NONE

Result: UNPROVEN

### AC04 — Apresentações honestas + Objetivo, Intenção e Ganho por módulo/passo (B6)

Expected: Deck 05 sem exageros e enriquecido com Objetivo/Intenção/Ganho em cada módulo/passo + slide de proposta de valor; Deck 04 atualizado (`v5.3.1`, Objetivo/Intenção/Ganho); `apresentacoes/` sincronizado.

Sources: `docs/raw_notes/DEM-007-rodada-5-parte-b-fluxo-e-apresentacoes.md`.

Required evidence: L1

Planned verification: `tests/test_r5_b6_presentations_honest_and_value.py`.

Observed evidence: NONE

Result: UNPROVEN
