---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-019 Consolidação Release v5.5.0 (Portal UX + Data Show no Estúdio + Code-Splitting + Flow-Gate v2/v3 + Docs/Decks)
description: Consolidate v5.5.0 maturity across both sibling repositories with Vite manualChunks code-splitting, Factory Portal UX fixes (Genie placeholder guard, Data Show 6 templates in Studio, collapsible mobile sidebar, ARIA labels), flow-gate HMAC v2/v3 compatibility, and honest v5.5.0 docs/presentations sync.
tags: [intentwise, delivery, release, v5.5.0, portal-ux, code-splitting, data-show, docs]
timestamp: 2026-12-31T23:05:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Fechar o ciclo de maturidade **`v5.5.0`** integrando otimização de bundle (`manualChunks`), correções P0/P1/P2 da auditoria UX do `Factory Portal`, compatibilidade `hmac-sha256-v2/v3` no `validate-factory-flow-gate.py` e sincronia completa e honesta de especificações, documentação e apresentações executivas nos dois repositórios.

## Outcome

Build otimizado de `apps/orders_bi_app` (`index` reduzido de `1,5 MB` para `272 kB`), `apps/factory_portal` corrigido e exibindo os 6 modelos Data Show, `scripts/validate-factory-flow-gate.py` compatível com `v2`/`v3`, documentação e decks sincronizados na `v5.5.0` e testes `tests/test_v550_release_maturity.py` 100% verdes.

## Target Experience

```text
docs/raw_notes/DEM-019-v550-release-maturity.md
  -> .intentwise/ready/IW-018-v550-release-maturity.md (APPROVED)
  -> delivery-graph DEM-019 (REQ-059..061, NODE-056..058)
  -> TDD RED -> GREEN + Build + PR #16 CI 2/2 GREEN -> Tag & GitHub Release v5.5.0
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Usuário abre o Estúdio Power BI Passo 2 e Passo 3 no Factory Portal | Encontra os 6 modelos Data Show disponíveis no Modo C e vê aviso claro de configuração quando `GENIE_SPACE_ID` é placeholder (nunca link quebrado) | Provado em `tests/test_v550_release_maturity.py` |
| `npm run build` em `apps/orders_bi_app` | Gera chunks separados (`vendor-echarts`, `vendor-motion`, `vendor-table`, `vendor-icons`, `index`) reduzindo o chunk principal de `1,5 MB` para `272 kB` | Provado por build Vite + `tests/test_v550_release_maturity.py` |
| `validate-factory-flow-gate.py` valida Task-Spec assinada em `v2` ou `v3` | Aceita formatos válidos `hmac-sha256-v2` e `hmac-sha256-v3` e continua reprovando assinaturas zeradas/fabricadas | Provado em `tests/test_v550_release_maturity.py` |

## Experience Rules

- Manter todas as tags históricas (`v5.2.0`, `v5.3.0`, `v5.3.1`, `v5.4.0`) intactas e ancestrais de `HEAD`.
- Nunca afirmar "100% validado"; declarar explicitamente o escopo ainda pendente (`hml`/`prod` ao vivo e renovação da prova Genie antes de `02/01/2027`).
- 100% UTF-8 sem mojibake e zero dados corporativos reais.

## Success Scenario

Todos os itens A2, A3 e A4 aprovados em TDD, `pytest`, `ruff`, build Vite e CI 2/2 verde nos dois repositórios, prontos para tag e GitHub Release `v5.5.0`.

## Consequential Decisions

### D001 — `manualChunks` no Vite + Data Show no Factory Portal + compatibilidade HMAC `v2`/`v3`

Choice: Separar bibliotecas pesadas em `vite.config.ts` via `manualChunks`, integrar os 6 modelos Data Show no Modo C do `Factory Portal`, proteger o botão Genie contra placeholders e ampliar `SIG_FORMAT_RE` para `v[23]`.

Rationale: Elimina gargalo de carregamento inicial e bugs P0 do Portal sem alterar APIs públicas nem enfraquecer gates de segurança.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-019-v550-release-maturity.md`.

Applicability: `apps/orders_bi_app/vite.config.ts`, `apps/factory_portal/`, `scripts/validate-factory-flow-gate.py`, `docs/`, `README.md`, `scripts/setup-windows.ps1`, `tests/`.

## Constraints

- Preservar compatibilidade de `test_docs_version_consistency.py`, `test_v540_release_maturity.py` e `test_privacy_sanitization.py`.

## Delivery Strategy Expectations

- TDD RED → GREEN, build Vite, evidências físicas `NODE-056..058`, PR #16 CI 2/2 verde e Release `v5.5.0`.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** aplicar A2, A3 e A4, abrir PR #16, aguardar CI 2/2 verde, mergear e publicar tag/Release `v5.5.0` nos dois repositórios.
- **Bloqueado:** editar `docs/GENIE-PARITY-PROOF.json` manualmente ou publicar no Power BI.

## Maintainability Expectations

- Sincronia exata da `v5.5.0` entre `fabrica-dge-if`, `fabrica-edd-converge` e `apresentacoes/`.

## Acceptance Criteria

### AC01 — Code-splitting Vite + Correções UX P0/P1/P2 do Factory Portal

Expected: `vite.config.ts` define `manualChunks` e `apps/factory_portal` expõe os 6 modelos Data Show, protege link placeholder do Genie, recolhe sidebar em `<=980px`, padroniza 5 Pontas e adiciona `aria-label`.

Sources: `docs/raw_notes/DEM-019-v550-release-maturity.md`.

Required evidence: L2

Planned verification: `tests/test_v550_release_maturity.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-019/evidence/NODE-056/evidence.json` (`npm run typecheck && npm run build` com chunks separados + pytest `-k 'portal or chunks'` exit 0).

Result: PASS

### AC02 — Flow-gate compatível com assinaturas HMAC `v2` e `v3`

Expected: `scripts/validate-factory-flow-gate.py` aceita `hmac-sha256-v2` e `hmac-sha256-v3` válidos e continua bloqueando assinaturas inválidas/zeradas.

Sources: `docs/raw_notes/DEM-019-v550-release-maturity.md`.

Required evidence: L2

Planned verification: `tests/test_v550_release_maturity.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-019/evidence/NODE-057/evidence.json` (pytest `tests/test_v550_release_maturity.py tests/test_r5_b1_flow_gate_hardening.py` exit 0).

Result: PASS

### AC03 — Docs, Specs, Portal e Apresentações sincronizados na `v5.5.0` (UTF-8 limpo)

Expected: `factory-blueprint.yaml` (`5.5.0`), `README.md`, `USER-PLAYBOOK.md`, `RELEASE-v5.0-AUDIT.md`, `setup-windows.ps1`, Portal e `01..05.html` + `apresentacoes/` sincronizados na `v5.5.0` sem mojibake nem dados sensíveis.

Sources: `docs/raw_notes/DEM-019-v550-release-maturity.md`.

Required evidence: L2

Planned verification: `tests/test_v550_release_maturity.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-019/evidence/NODE-058/evidence.json` (pytest `tests/test_v550_release_maturity.py tests/test_docs_version_consistency.py tests/test_privacy_sanitization.py` exit 0).

Result: PASS

## Actual Change Surface

- `apps/orders_bi_app/vite.config.ts` + `dist/`: `manualChunks` separando `vendor-echarts`, `vendor-motion`, `vendor-table` e `vendor-icons` (`index` reduzido para `272 kB`).
- `apps/factory_portal/{public/index.html,server/index.mjs}`: versão `v5.5.0`, 6 modelos Data Show no Modo C + link `/bi/`, guarda `isPlaceholderGenie` para evitar link quebrado `<workspace-host>`, menu recolhível em `<= 980px`, rótulos `5 Pontas`, `aria-label` em `<select>`/`<input type="file">` e espaçamento na lista Git.
- `scripts/validate-factory-flow-gate.py`: `SIG_FORMAT_RE` aceita `hmac-sha256-v2` e `hmac-sha256-v3` preservando rejeição de assinaturas zeradas/forjadas.
- `docs/spec/factory-blueprint.yaml`, `README.md`, `docs/USER-PLAYBOOK.md`, `docs/RELEASE-v5.0-AUDIT.md`, `scripts/setup-windows.ps1`, `docs/architecture/{01,03,04,05}-*.html` + `apresentacoes/`: sincronizados na `v5.5.0` preservando histórico `v5.4.0`/`v5.3.1`/`v5.3.0`.
- `tests/test_v550_release_maturity.py` + `tests/test_v540_release_maturity.py`: 25/25 testes verdes.

## Delivery Retrospective

### Implementation Summary

Consolidada a release `v5.5.0` unindo code-splitting Vite, correções P0/P1/P2 do Factory Portal, compatibilidade HMAC `v2`/`v3` no flow-gate e sincronia de toda a documentação e apresentações.

### How It Works

`vite.config.ts` separa vendor chunks pesados em cache independente; o Factory Portal valida placeholders do Genie antes de habilitar o botão externo e expõe todos os 6 modelos Data Show no Modo C; `validate-factory-flow-gate.py` aceita assinaturas `v2` e `v3` íntegras; e toda a documentação/apresentações reflete factualmente o estado `v5.5.0`.

### Autonomous Decisions

Adotada compatibilidade `>= (5, 4)` em `test_v540_release_maturity.py` para manter o guardrail histórico válido sem enfraquecê-lo, complementado pelo novo gate `test_v550_release_maturity.py`.

### Drawbacks and Residual Risks

A renovação ao vivo de `docs/GENIE-PARITY-PROOF.json` (válida até `2027-01-02T13:11:24Z`) e a execução em `hml`/`prod` continuam dependentes da disponibilidade do Serverless Starter Warehouse no Databricks, explicitamente documentado em `RELEASE-v5.0-AUDIT.md`.

### Verification Summary

- `npm run typecheck && npm run build`: PASS (`index` `272.60 kB`, chunks vendor separados).
- `pytest -q` (`test_v550_release_maturity.py`, `test_v540_release_maturity.py`, `test_docs_version_consistency.py`, `test_r5_b1_flow_gate_hardening.py`, `test_r5_b6_presentations_honest_and_value.py`, `test_privacy_sanitization.py`): 25/25 passed.
- `ruff`: All checks passed.

## Knowledge Promotion

- **Padrão reutilizável:** Guardrails de release (`test_v5X0_release_maturity.py`) devem checar `>= (major, minor)` em vez de igualdade estrita para não travar releases subsequentes, deixando a versão exata no teste da release vigente.
