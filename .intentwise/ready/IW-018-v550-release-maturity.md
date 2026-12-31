---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-019 Consolidação Release v5.5.0 (Portal UX + Data Show no Estúdio + Code-Splitting + Flow-Gate v2/v3 + Docs/Decks)
description: Consolidate v5.5.0 maturity across both sibling repositories with Vite manualChunks code-splitting, Factory Portal UX fixes (Genie placeholder guard, Data Show 6 templates in Studio, collapsible mobile sidebar, ARIA labels), flow-gate HMAC v2/v3 compatibility, and honest v5.5.0 docs/presentations sync.
tags: [intentwise, delivery, release, v5.5.0, portal-ux, code-splitting, data-show, docs]
timestamp: 2026-12-31T23:00:00Z
---

# Intentwise Delivery Contract

Status: APPROVED

## Intent

Fechar o ciclo de maturidade **`v5.5.0`** integrando otimização de bundle (`manualChunks`), correções P0/P1/P2 da auditoria UX do `Factory Portal`, compatibilidade `hmac-sha256-v2/v3` no `validate-factory-flow-gate.py` e sincronia completa e honesta de especificações, documentação e apresentações executivas nos dois repositórios.

## Outcome

Build otimizado de `apps/orders_bi_app`, `apps/factory_portal` corrigido e exibindo os 6 modelos Data Show, `scripts/validate-factory-flow-gate.py` compatível com `v2`/`v3`, documentação e decks sincronizados na `v5.5.0` e testes `tests/test_v550_release_maturity.py` 100% verdes.

## Target Experience

```text
docs/raw_notes/DEM-019-v550-release-maturity.md
  -> .intentwise/ready/IW-018-v550-release-maturity.md (APPROVED)
  -> delivery-graph DEM-019 (REQ-059..061, NODE-056..058)
  -> TDD RED -> GREEN + Build + Portal QA + PR #16 CI 2/2 GREEN -> Tag & GitHub Release v5.5.0
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Usuário abre o Estúdio Power BI Passo 2 e Passo 3 no Factory Portal | Encontra os 6 modelos Data Show disponíveis no Modo C e vê aviso claro de configuração quando `GENIE_SPACE_ID` é placeholder (nunca link quebrado) | Provado em `tests/test_v550_release_maturity.py` |
| `npm run build` em `apps/orders_bi_app` | Gera chunks separados (`vendor-echarts`, `vendor-motion`, `vendor-table`, `index`) reduzindo o chunk principal do app | Provado por build Vite + `tests/test_v550_release_maturity.py` |
| `validate-factory-flow-gate.py` valida Task-Spec assinada em `v2` ou `v3` | Aceita formatos válidos `hmac-sha256-v2` e `hmac-sha256-v3` e continua reprovando assinaturas zeradas/fabricadas | Provado em `tests/test_v550_release_maturity.py` |

## Experience Rules

- Manter todas as tags históricas (`v5.2.0`, `v5.3.0`, `v5.3.1`, `v5.4.0`) intactas e ancestrais de `HEAD`.
- Nunca afirmar "100% validado"; declarar explicitamente o escopo ainda pendente (`hml`/`prod` ao vivo e renovação da prova Genie antes de `02/01/2027`).
- 100% UTF-8 sem mojibake e zero dados corporativos reais.

## Success Scenario

Todos os itens A2, A3 e A4 aprovados em TDD, `pytest`, `ruff`, build Vite, QA do Portal e CI 2/2 verde nos dois repositórios, prontos para tag e GitHub Release `v5.5.0`.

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

### AC02 — Flow-gate compatível com assinaturas HMAC `v2` e `v3`

Expected: `scripts/validate-factory-flow-gate.py` aceita `hmac-sha256-v2` e `hmac-sha256-v3` válidos e continua bloqueando assinaturas inválidas/zeradas.

Sources: `docs/raw_notes/DEM-019-v550-release-maturity.md`.

Required evidence: L2

Planned verification: `tests/test_v550_release_maturity.py`.

### AC03 — Docs, Specs, Portal e Apresentações sincronizados na `v5.5.0` (UTF-8 limpo)

Expected: `factory-blueprint.yaml` (`5.5.0`), `README.md`, `USER-PLAYBOOK.md`, `RELEASE-v5.0-AUDIT.md`, `setup-windows.ps1`, Portal e `01..05.html` + `apresentacoes/` sincronizados na `v5.5.0` sem mojibake nem dados sensíveis.

Sources: `docs/raw_notes/DEM-019-v550-release-maturity.md`.

Required evidence: L2

Planned verification: `tests/test_v550_release_maturity.py`.
