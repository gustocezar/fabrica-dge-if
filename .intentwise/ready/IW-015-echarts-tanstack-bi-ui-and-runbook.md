---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-016 Gráficos Dinâmicos Apache ECharts + TanStack Table no React BI App, Codegen ECharts e Runbook Copilot CLI
description: Upgrade apps/orders_bi_app with dynamic Apache ECharts visuals, cross-filtering, Dark/Light theme, and TanStack Table; add ECharts TSX codegen to the Power BI migration orchestrator; and publish docs/COPILOT-CLI-MIGRATION-RUNBOOK.md.
tags: [intentwise, delivery, react, echarts, tanstack-table, powerbi, copilot-cli]
timestamp: 2026-12-31T21:25:00Z
---

# Intentwise Delivery Contract

Status: APPROVED

## Intent

Substituir os gráficos básicos estáticos em HTML/SVG por visualizações dinâmicas, modernas e interativas em React usando **Apache ECharts + TanStack Table** (com animações fluidas, cross-filtering ao clicar, exportação PNG/CSV, Dark/Light mode e preservação estrita das travas de moeda nativa/BRL), gerar o mesmo padrão ECharts no orquestrador de migração Power BI e entregar o runbook passo a passo para o Copilot CLI corporativo.

## Outcome

`apps/orders_bi_app` atualizado e compilado (`tsc --noEmit && vite build`), gerador `echarts_codegen.py` integrado ao `scripts/pbi-migration-orchestrator.py` e `docs/COPILOT-CLI-MIGRATION-RUNBOOK.md` publicado nos dois repositórios, com QA visual real no navegador e CI 2/2 verde.

## Target Experience

```text
docs/raw_notes/DEM-016-echarts-tanstack-bi-ui-and-runbook.md
  -> .intentwise/ready/IW-015-echarts-tanstack-bi-ui-and-runbook.md (APPROVED)
  -> delivery-graph DEM-016 (REQ-051..053, NODE-048..050)
  -> TDD RED -> GREEN + npm run typecheck && npm run build + Browser Visual QA -> PR #13 CI 2/2 GREEN
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Usuário clica em uma barra/fatia nos gráficos Apache ECharts de `orders_bi_app` | Aplica cross-filtering dinâmico por país em todos os KPIs, gráficos e tabela; novo clique limpa o filtro | Provado por `tests/test_echarts_bi_ui_and_runbook.py` + build Vite + QA visual no navegador |
| Usuário busca/ordena/exporta CSV na tabela TanStack Table ou alterna Dark/Light e Bookmarks de visão | Atualiza estado instantaneamente sem recarregar página e sem violar regras de moeda nativa/BRL | Provado em `apps/orders_bi_app` (`tsc --noEmit && vite build`) |
| Engenheiro executa `scripts/pbi-migration-orchestrator.py --input model.pbit --out-dir out/` | Gera `EChartsDashboard.tsx` dinâmico com cross-filtering + guarda de `dados.json` ausente + zero mojibake | Provado em `tests/test_echarts_bi_ui_and_runbook.py` |

## Experience Rules

- Preservar 100% das travas existentes (`mixedCurrencies`, `byCurrency`, `BCB PTAX USD + Frankfurter/BCE MXN`, zero `(R$)` em gráfico multi-país, erro HTTP 503 sem KPI de exemplo).
- 100% fixtures sintéticas genéricas; zero dados/nomes corporativos; zero publicação no Power BI.
- Todo commit carrega o ID completo `DEM-016`.

## Success Scenario

Build TypeScript + Vite limpo, suíte TDD verde, QA visual no navegador confirmado sem erros de console e GitHub Actions 2/2 verde nos dois repositórios.

## Consequential Decisions

### D001 — Apache ECharts (`echarts`) + TanStack Table (`@tanstack/react-table`) como padrão visual React da fábrica

Choice: Adotar `echarts` (Apache 2.0, mesmo motor do `@databricks/appkit-ui`) + `@tanstack/react-table` + `lucide-react` em `apps/orders_bi_app` e no gerador `src/databricks_factory/powerbi/echarts_codegen.py`.

Rationale: Entrega animações fluidas, cross-filtering, exportação PNG/CSV, suporte a dezenas de milhares de pontos em Canvas e funcionamento 100% offline/local ou em Databricks Apps.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-016-echarts-tanstack-bi-ui-and-runbook.md`.

Applicability: `apps/orders_bi_app/`, `src/databricks_factory/powerbi/echarts_codegen.py`, `scripts/pbi-migration-orchestrator.py`, `docs/COPILOT-CLI-MIGRATION-RUNBOOK.md`, `tests/`.

## Constraints

- `apps/orders_bi_app` deve compilar com `npx tsc --noEmit && npm run build` sem erros.
- Zero dados pessoais/corporativos; `test_privacy_sanitization.py` verde.

## Delivery Strategy Expectations

- TDD RED → GREEN, build Vite, QA visual no navegador, evidências físicas `NODE-048..050` e PR #13 CI 2/2 verde.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** instalar `echarts`, `@tanstack/react-table` e `lucide-react` em `apps/orders_bi_app`, implementar componentes + codegen + runbook, rodar QA visual, abrir PR #13 e mesclar após CI 2/2 verde.
- **Bloqueado:** publicar no Power BI ou incluir dados de empresas reais.

## Maintainability Expectations

- Paridade exata de `apps/orders_bi_app/`, `src/databricks_factory/powerbi/echarts_codegen.py`, `scripts/pbi-migration-orchestrator.py` e `docs/COPILOT-CLI-MIGRATION-RUNBOOK.md` entre ambos os repositórios.

## Acceptance Criteria

### AC01 — `apps/orders_bi_app` com Apache ECharts, TanStack Table, cross-filtering e Dark/Light

Expected: Componentes `EChartCanvas.tsx`, `ExecutiveCharts.tsx`, `LineageDataTable.tsx` e `App.tsx` compilam com `tsc --noEmit && vite build`, preservam regras de moeda e passam QA visual.

Sources: `docs/raw_notes/DEM-016-echarts-tanstack-bi-ui-and-runbook.md`.

Required evidence: L2

Planned verification: `tests/test_echarts_bi_ui_and_runbook.py`.

### AC02 — Gerador `echarts_codegen.py` integrado ao `scripts/pbi-migration-orchestrator.py`

Expected: Orquestrador gera `EChartsDashboard.tsx` dinâmico com cross-filtering e proteção de `dados.json` ausente, livre de mojibake UTF-8.

Sources: `docs/raw_notes/DEM-016-echarts-tanstack-bi-ui-and-runbook.md`.

Required evidence: L2

Planned verification: `tests/test_echarts_bi_ui_and_runbook.py`.

### AC03 — Runbook oficial Copilot CLI (`docs/COPILOT-CLI-MIGRATION-RUNBOOK.md`)

Expected: Documento contém o fluxo de 7 etapas, prompt pronto para Copilot CLI, protocolo Windows `BaseContainer` e checklist honesto de pendências de maturidade.

Sources: `docs/raw_notes/DEM-016-echarts-tanstack-bi-ui-and-runbook.md`.

Required evidence: L2

Planned verification: `tests/test_echarts_bi_ui_and_runbook.py`.
