---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-005 Rodada 4 Parte B — Fluxo da Intenção à Entrega, Gates de Fluxo, Evidências, Status Semanal, Portal Cloud e Apresentações
description: Enforce end-to-end factory workflow harmony (B1–B6): retroactive ledger for Rodadas 1-3, CI flow gate, DGE evidence command verifier, dynamic weekly status, Databricks App portal path/capability hardening, and v5.3.0 presentation alignment.
tags: [intentwise, delivery, governance, ci, dge, portal, weekly-status, rodada-4]
timestamp: 2026-12-27T14:40:00Z
---

# Intentwise Delivery Contract

Status: APPROVED

## Intent

Fechar os 6 achados de fluxo e governança da **Rodada 4 — Parte B (`B1`–`B6`)**: (B1) registrar as rodadas anteriores (1–3) de forma explicitamente retroativa sem simular aprovação prévia, (B2) exigir no CI demanda/contrato aprovado ou Task-Spec válida para mudanças em `src/`, `resources/`, `apps/` e `ontology/` (com exceção justificada `FLOW-WAIVER:`), (B3) impedir que provas vazias como `echo ok` concluam nós do DGE conferindo correspondência e reexecução no CI, (B4) corrigir o status semanal para ler `tasks/_state.yaml` no EDD, calcular próximo marco dinamicamente e apontar commits sem demanda, (B5) corrigir o Portal no Databricks App (`FACTORY_STATE_DIR` no `intake-scan`, `npx --no-install`, detecção de capacidades cloud e `propose-pr` com arquivos reais alterados), e (B6) sincronizar `/apresentacoes`, subir versão futura para `5.3.0` sem mover `v5.2.0` e declarar honestamente o que foi executado vs. capacidade disponível.

## Outcome

O CI bloqueia mudanças de código sem demanda/tarefa ou com evidência vazia (`echo ok`), o status semanal reflete o estado real em DGE-IF e EDD, o Portal opera com transparência e segurança na nuvem e todas as apresentações e metadados estão alinhados para `v5.3.0` sem alterar a tag `v5.2.0` nem `docs/GENIE-PARITY-PROOF.json`.

## Target Experience

```text
docs/raw_notes/DEM-004-rodada-4-parte-b-fluxo-governanca.md
  -> .intentwise/ready/IW-004-rodada-4-parte-b-fluxo.md
  -> delivery-graph DEM-004 (retroativo R1-R3) + DEM-005 (REQ-015..REQ-020, NODE-014..NODE-019)
  -> scripts/validate-factory-flow-gate.py + scripts/validate-dge-evidences.py
  -> scripts/generate-weekly-status.py + Portal cloud hardening + decks v5.3.0
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| PR altera `src/` sem `DEM-###` aprovado / `T-*` ou `FLOW-WAIVER:` | `validate-factory-flow-gate.py` retorna código `1` | Provado em `tests/test_r4_b1_b2_retroactive_and_flow_gate.py` |
| Evidência gravada executa `echo ok` para validação `pytest -v` | `validate-dge-evidences.py` reprova com código `1` | Provado em `tests/test_r4_b3_dge_evidence_integrity.py` |
| `generate-weekly-status.py` roda no EDD | Lê `tasks/_state.yaml`, mostra progresso real, próximo marco calculado e commits sem demanda | Provado em `tests/test_r4_b4_weekly_status_reality.py` |
| Nota salva em `FACTORY_STATE_DIR/docs/raw_notes/` + `intake-scan` | Nota detectada como `NEW`; `npx --no-install`; botões cloud sem binário retornam `501`/desabilitados; `propose-pr` lista arquivos alterados reais | Provado em `tests/test_r4_b5_portal_cloud_paths_and_pr.py` |
| Verificação de versões e apresentações | `spec_version: 5.3.0`, `/apresentacoes` sincronizado, tag `v5.2.0` intacta | Provado em `tests/test_r4_b6_presentations_and_versioning.py` |

## Experience Rules

- Nunca simular aprovação prévia ou alterar timestamps históricos no registro retroativo das Rodadas 1–3.
- Nunca mover a tag `v5.2.0` nem alterar `docs/GENIE-PARITY-PROOF.json`.
- Nenhuma ação do Portal pode usar `npx` sem `--no-install`.

## Success Scenario

Todos os 6 itens (`B1`–`B6`) possuem testes RED → GREEN provados localmente, evidências `EVD-001` reais em `NODE-014..NODE-019` verificadas pelo próprio `validate-dge-evidences.py`, e zero regressões na suíte completa.

## Consequential Decisions

### D001 — Exceção auditável de fluxo via `FLOW-WAIVER:` (B2)

Choice: Exigir `DEM-###` aprovado (DGE-IF) ou `T-*` validada e selada (EDD) para mudanças em `src/`, `resources/`, `apps/` ou `ontology/`, permitindo bypass somente com justificativa explícita `FLOW-WAIVER: <motivo>` na mensagem de commit ou arquivo `docs/FLOW-WAIVERS.md`.

Rationale: Fecha o buraco de governança no CI sem travar hotfixes emergenciais auditáveis.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-004-rodada-4-parte-b-fluxo-governanca.md`.

Applicability: Aplicável a todos os PRs e pushes nos workflows de CI dos dois repositórios.

### D002 — Nova versão `5.3.0` sem reescrever `v5.2.0` (B6)

Choice: Manter a tag `v5.2.0` imutável e atualizar `spec_version` + docs + apresentações para `5.3.0` para o próximo corte autorizado.

Rationale: Preserva imutabilidade de releases já publicadas.

Evidence basis: repository

Sources: `docs/spec/factory-blueprint.yaml`, `docs/raw_notes/DEM-004-rodada-4-parte-b-fluxo-governanca.md`.

Applicability: Aplicável a toda evolução pós-tag.

## Constraints

- Branch `fix/rodada-4-parte-a`; sem `push`, `merge`, `tag`, `deploy` e sem consultar Databricks.
- `docs/GENIE-PARITY-PROOF.json` intocado.

## Delivery Strategy Expectations

- TDD RED → GREEN para B1–B6 + execução de `validate-dge-evidences.py` e `validate-factory-flow-gate.py` sobre o próprio repositório.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: DEFERRED

## Agent Autonomy

- **Permitido:** registrar `DEM-004` (retroativo) e `DEM-005` (`B1`–`B6`), implementar B1–B6 com TDD na branch local `fix/rodada-4-parte-a` e gravar evidências reais.
- **Bloqueado:** `push`, `merge`, `tag`, `deploy`, acesso ao Databricks e edição de `docs/GENIE-PARITY-PROOF.json`.

## Maintainability Expectations

- `validate-factory-flow-gate.py` e `validate-dge-evidences.py` rodam automaticamente em CI e impedem regressão de governança.

## Acceptance Criteria

### AC01 — Registro retroativo honesto das Rodadas 1–3 (B1)

Expected: Rodadas 1–3 registradas explicitamente como retroativas sem simular aprovação prévia em `docs/RETROACTIVE-WORK-LEDGER.md` e `DEM-004`.

Sources: `docs/raw_notes/DEM-004-rodada-4-parte-b-fluxo-governanca.md`.

Required evidence: L1

Planned verification: `tests/test_r4_b1_b2_retroactive_and_flow_gate.py`.

Observed evidence: NONE

Result: UNPROVEN

### AC02 — CI exige demanda/tarefa aprovada ou `FLOW-WAIVER:` (B2)

Expected: `scripts/validate-factory-flow-gate.py` reprova mudanças em `src/`, `resources/`, `apps/` ou `ontology/` sem demanda/tarefa válida e está integrado aos workflows de CI (junto com validação das tarefas no EDD).

Sources: `docs/raw_notes/DEM-004-rodada-4-parte-b-fluxo-governanca.md`.

Required evidence: L2

Planned verification: `tests/test_r4_b1_b2_retroactive_and_flow_gate.py`.

Observed evidence: NONE

Result: UNPROVEN

### AC03 — Verificador de evidências bloqueia `echo ok` e reexecuta provas no CI (B3)

Expected: `scripts/validate-dge-evidences.py` reprova prova gravada com `echo ok` quando o nó exige `pytest`, aprova provas autênticas e roda no CI.

Sources: `docs/raw_notes/DEM-004-rodada-4-parte-b-fluxo-governanca.md`.

Required evidence: L2

Planned verification: `tests/test_r4_b3_dge_evidence_integrity.py`.

Observed evidence: NONE

Result: UNPROVEN

### AC04 — Status semanal lê `tasks/_state.yaml` no EDD, calcula marco dinâmico e lista commits sem demanda (B4)

Expected: `scripts/generate-weekly-status.py` exibe progresso real no EDD (nunca `0/0`), calcula o próximo marco dinamicamente, reporta commits sem demanda como pendência e atualiza `docs/reports/weekly/`.

Sources: `docs/raw_notes/DEM-004-rodada-4-parte-b-fluxo-governanca.md`.

Required evidence: L2

Planned verification: `tests/test_r4_b4_weekly_status_reality.py`.

Observed evidence: NONE

Result: UNPROVEN

### AC05 — Portal seguro no Databricks App (`FACTORY_STATE_DIR`, `npx --no-install`, capacidades cloud, PR real) (B5)

Expected: `intake-scan` varre `FACTORY_STATE_DIR/docs/raw_notes`, Portal usa `npx --no-install`, expõe/respeita `capabilities` cloud e `propose-pr` lista arquivos alterados reais.

Sources: `docs/raw_notes/DEM-004-rodada-4-parte-b-fluxo-governanca.md`.

Required evidence: L2

Planned verification: `tests/test_r4_b5_portal_cloud_paths_and_pr.py`.

Observed evidence: NONE

Result: UNPROVEN

### AC06 — Apresentações, `spec_version: 5.3.0` e transparência de capacidades EDD (B6)

Expected: `spec_version: 5.3.0` sem mover `v5.2.0`, `/apresentacoes` sincronizado, slides do EDD distinguem executado vs. capacidade disponível e afirmação de prova física respaldada por B3.

Sources: `docs/raw_notes/DEM-004-rodada-4-parte-b-fluxo-governanca.md`.

Required evidence: L1

Planned verification: `tests/test_r4_b6_presentations_and_versioning.py`.

Observed evidence: NONE

Result: UNPROVEN
