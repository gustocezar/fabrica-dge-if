---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-015 Consolidação v5.4.0 — Orquestrador E2E Power BI, Sincronia Documental e Apresentações
description: Wire Blocks 1–3 into a single end-to-end Power BI migration readiness orchestrator CLI and synchronize blueprint spec, documentation, audit report, weekly status, and executive presentations to v5.4.0.
tags: [intentwise, delivery, release, v5.4.0, powerbi, orchestrator, docs, presentations]
timestamp: 2026-12-31T20:15:00Z
---

# Intentwise Delivery Contract

Status: APPROVED

## Intent

Unificar todos os 12 motores de hardening Power BI entregues nos Blocos 1–3 (`P0.1`–`P2.4`) em uma CLI única de orquestração ponta a ponta (`scripts/pbi-migration-orchestrator.py`) e sincronizar toda a especificação, documentação operacional, auditoria factual e apresentações executivas para o marco `v5.4.0`.

## Outcome

CLI `scripts/pbi-migration-orchestrator.py` provada em TDD sobre `.pbit` multi-tabela sintético, blueprint/docs/playbook/audit/weekly-status atualizados para `v5.4.0` (sem mover tags históricas `v5.2.0`/`v5.3.0`/`v5.3.1`) e decks executivos sincronizados com `../apresentacoes/`.

## Target Experience

```text
docs/raw_notes/DEM-015-v540-pbi-orchestrator-and-docs-sync.md
  -> .intentwise/ready/IW-014-v540-pbi-orchestrator-and-docs-sync.md (APPROVED)
  -> delivery-graph DEM-015 (REQ-048..050, NODE-045..047)
  -> TDD RED -> GREEN -> PR #12 CI 2/2 GREEN -> tag v5.4.0
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Usuário executa `scripts/pbi-migration-orchestrator.py --input model.pbit --out-dir out/` | Executa proveniência SHA-256, extração de contexto/bookmarks, tradução DAX + M, validação de referências + linhagem tipada, matriz de taxonomia anti-falso-positivo, emissão HTML/TSX + `index.html` sem `file://` e checagem anti-mojibake | Provado em `tests/test_pbi_migration_orchestrator.py` |
| Versão da especificação e docs avançam para `v5.4.0` | `factory-blueprint.yaml` = `5.4.0`, tags históricas `v5.2.0`/`v5.3.0`/`v5.3.1` intactas, `setup-windows.ps1`, `README.md`, `USER-PLAYBOOK.md`, `RELEASE-v5.0-AUDIT.md` e `WEEKLY-STATUS.md` sincronizados | Provado em `tests/test_v540_release_maturity.py` |
| Apresentações executivas em `docs/architecture/` e `../apresentacoes/` | Todos os decks e `apresentacoes/index.html` exibem `v5.4.0` com o pacote P0/P1/P2 e mantêm transparência factual | Provado em `tests/test_v540_release_maturity.py` |

## Experience Rules

- 100% fixtures sintéticas genéricas; zero dados/nomes corporativos; `test_privacy_sanitization.py` verde.
- Nunca publicar ou alterar relatórios no Power BI; nunca alterar manualmente a data de `docs/GENIE-PARITY-PROOF.json`.
- Todo commit carrega o ID completo `DEM-015`.

## Success Scenario

Orquestrador E2E, docs e decks validados em TDD, `NODE-045..047` concluídos com evidências físicas, CI 2/2 verde nos dois repositórios e tag `v5.4.0` pronta.

## Consequential Decisions

### D001 — CLI única `scripts/pbi-migration-orchestrator.py` sobre `src/databricks_factory/powerbi/`

Choice: Orquestrar todos os módulos P0–P2 a partir de uma única CLI determinística e offline-first, emitindo `migration_readiness_report.json` + artefatos HTML/TSX UTF-8 + `index.html`.

Rationale: Dá ao engenheiro e ao agente um único ponto de entrada auditável que impede falsos positivos de homologação.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-015-v540-pbi-orchestrator-and-docs-sync.md`.

Applicability: `scripts/pbi-migration-orchestrator.py`, `docs/`, `apresentacoes/`, `tests/`.

## Constraints

- Preservar tags históricas `v5.2.0`, `v5.3.0` e `v5.3.1` imutáveis.
- Zero dados sensíveis ou caminhos locais em arquivos versionados.

## Delivery Strategy Expectations

- TDD RED → GREEN, evidências físicas `NODE-045..047`, PR #12 CI 2/2 verde e merge na `main`.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** implementar orquestrador E2E, atualizar docs/decks para `v5.4.0`, abrir PR #12, mesclar após CI 2/2 verde e criar tag `v5.4.0`.
- **Bloqueado:** incluir dados de clientes reais, editar manualmente `GENIE-PARITY-PROOF.json` ou publicar no Power BI.

## Maintainability Expectations

- Paridade total de `scripts/pbi-migration-orchestrator.py`, docs de versão `v5.4.0` e apresentações entre `fabrica-dge-if` e `fabrica-edd-converge`.

## Acceptance Criteria

### AC01 — Orquestrador E2E Power BI (P0+P1+P2)

Expected: `scripts/pbi-migration-orchestrator.py` processa `.pbit` sintético multi-tabela e gera relatório completo com proveniência, DAX/M, linhagem tipada, matriz anti-falso-positivo, HTML/TSX e índice UTF-8 sem mojibake.

Sources: `docs/raw_notes/DEM-015-v540-pbi-orchestrator-and-docs-sync.md`.

Required evidence: L2

Planned verification: `tests/test_pbi_migration_orchestrator.py`.

### AC02 — Sincronia `v5.4.0` em spec, docs, auditoria e setup Windows

Expected: `spec_version: "5.4.0"`, tags históricas preservadas, README, playbook, auditoria, `setup-windows.ps1` e `WEEKLY-STATUS.md` sincronizados.

Sources: `docs/raw_notes/DEM-015-v540-pbi-orchestrator-and-docs-sync.md`.

Required evidence: L2

Planned verification: `tests/test_v540_release_maturity.py`.

### AC03 — Apresentações executivas sincronizadas (`v5.4.0`)

Expected: `docs/architecture/01..05.html` e `../apresentacoes/` idênticos, atualizados para `v5.4.0` e livres de mojibake UTF-8.

Sources: `docs/raw_notes/DEM-015-v540-pbi-orchestrator-and-docs-sync.md`.

Required evidence: L2

Planned verification: `tests/test_v540_release_maturity.py`.
