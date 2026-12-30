---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-008 Licença MIT Completa e Higienização de Dados Sigilosos/Ambiente
description: Enforce MIT license metadata across LICENSE, pyproject.toml, package.json files and presentations, redact all real Databricks execution/pipeline/job/run/statement/conversation IDs and local user handles from tracked files, and harden the privacy/license TDD gate.
tags: [intentwise, delivery, license, mit, privacy, security]
timestamp: 2026-12-30T12:15:00Z
---

# Intentwise Delivery Contract

Status: APPROVED

## Intent

Assegurar que o repositório esteja 100% pronto para uso sob **Licença MIT** (em `LICENSE`, `pyproject.toml`, `package.json`, `apps/*/package.json` e apresentações) e livre de qualquer dado sigiloso, vínculo corporativo ou identificador real de execuções/pipelines/jobs/runs/statements/conversations do workspace Databricks.

## Outcome

Todos os manifestos do projeto declaram licença `MIT` de forma consistente; nenhum arquivo rastreado contém IDs reais de pipeline/job/run/statement/app-deployment/conversation ou usuário local `human:<local-user>`; e `tests/test_privacy_sanitization.py` bloqueia automaticamente qualquer regressão no CI.

## Target Experience

```text
docs/raw_notes/DEM-008-mit-license-and-privacy-hygiene.md
  -> .intentwise/ready/IW-007-mit-license-and-privacy-hygiene.md (APPROVED)
  -> delivery-graph DEM-008 (REQ-032, NODE-029)
  -> TDD RED -> GREEN em tests/test_privacy_sanitization.py + manifestos MIT + redação de IDs reais
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Inspeção de `LICENSE`, `pyproject.toml` e todos `package.json` | Todos declaram explicitamente licença `MIT` | Provado em `tests/test_privacy_sanitization.py` |
| Varredura dos arquivos rastreados (`git ls-files`) | Zero IDs reais de pipeline, update, deployment, job, run, SQL statement, app deployment, Genie conversation/message ou `human:<local-user>` | Provado em `tests/test_privacy_sanitization.py` |
| Validação de `docs/GENIE-PARITY-PROOF.json` | `validated_at`, `ok`, `comparisons` e `discrepancies` permanecem inalterados; apenas IDs de telemetria são redigidos | Provado por `tests/test_genie_parity_5way.py` + `tests/test_privacy_sanitization.py` |

## Experience Rules

- Não alterar `validated_at`, `ok` ou valores de paridade de `docs/GENIE-PARITY-PROOF.json`.
- Todo commit carrega o ID completo `DEM-008`.
- Nunca gravar segredos reais nem strings literais sensíveis diretamente em testes (construção dinâmica).

## Success Scenario

Teste TDD em `tests/test_privacy_sanitization.py` falha antes (RED), passa após a higienização e declaração MIT (GREEN), `NODE-029` fecha com evidência física reexecutável e CI passa 2/2 verde.

## Consequential Decisions

### D001 — Redigir IDs de telemetria preservando integridade factual da prova da Genie

Choice: Substituir apenas `conversation_id`, `message_id` e `statement_id` em `docs/GENIE-PARITY-PROOF.json` por placeholders `<REDACTED_*>`, sem tocar em `validated_at`, `ok`, `comparisons` ou métricas.

Rationale: Remove qualquer identificador real do workspace mantendo 100% intacta a validade temporal e numérica da prova ao vivo.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-008-mit-license-and-privacy-hygiene.md`.

Applicability: `docs/GENIE-PARITY-PROOF.json`, `docs/GENIE-PARITY-PROOF.md`, `docs/RELEASE-*.md`, `docs/DATA-GOVERNANCE-CATALOG.*`.

## Constraints

- Manter tags históricas `v5.2.0` e `v5.3.0` imutáveis; não criar tag `v5.3.1` nesta entrega; não consultar Databricks.

## Delivery Strategy Expectations

- Executar TDD RED → GREEN, registrar evidência física `NODE-029`, validar gates e integrar via PR com CI verde.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: DEFERRED

## Agent Autonomy

- **Permitido:** registrar `DEM-008`, aplicar licença MIT em manifestos, redigir IDs reais de execução/telemetria, fortalecer `tests/test_privacy_sanitization.py`, sincronizar `apresentacoes/`, abrir PR e mesclar após CI verde.
- **Bloqueado:** alterar datas/resultados da prova da Genie, reescrever histórico git sem autorização explícita ou consultar Databricks.

## Maintainability Expectations

- `tests/test_privacy_sanitization.py` permanece em paridade entre `fabrica-dge-if` e `fabrica-edd-converge`.

## Acceptance Criteria

### AC01 — Licença MIT completa e redação total de IDs reais e dados sigilosos

Expected: `LICENSE`, `pyproject.toml`, `package.json`, `apps/orders_bi_app/package.json` e `apps/cockpit/package.json` declaram licença `MIT`; nenhum arquivo rastreado contém IDs reais de execução Databricks ou `human:<local-user>`; `tests/test_privacy_sanitization.py` prova ambos os invariantes.

Sources: `docs/raw_notes/DEM-008-mit-license-and-privacy-hygiene.md`.

Required evidence: L2

Planned verification: `tests/test_privacy_sanitization.py`.

Observed evidence: NONE

Evidence: Pending TDD execution on NODE-029.

Result: UNPROVEN
