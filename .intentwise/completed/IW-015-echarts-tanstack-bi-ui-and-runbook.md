---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-016 Gráficos Dinâmicos Apache ECharts + TanStack Table no React BI App, Codegen ECharts e Runbook Copilot CLI
description: Upgrade apps/orders_bi_app with dynamic Apache ECharts visuals, cross-filtering, Dark/Light theme, and TanStack Table; add ECharts TSX codegen to the Power BI migration orchestrator; and publish docs/COPILOT-CLI-MIGRATION-RUNBOOK.md.
tags: [intentwise, delivery, react, echarts, tanstack-table, powerbi, copilot-cli]
timestamp: 2026-12-31T21:30:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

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

Applicability: `apps/orders_bi_app/`, `src/databricks_factory/powerbi/echarts_codegen.py`, `src/databricks_factory/powerbi/__init__.py`, `scripts/pbi-migration-orchestrator.py`, `docs/COPILOT-CLI-MIGRATION-RUNBOOK.md`, `tests/`.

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

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-016/evidence/NODE-048/artifacts/EVD-001-command.json`.

Result: PASS

### AC02 — Gerador `echarts_codegen.py` integrado ao `scripts/pbi-migration-orchestrator.py`

Expected: Orquestrador gera `EChartsDashboard.tsx` dinâmico com cross-filtering e proteção de `dados.json` ausente, livre de mojibake UTF-8.

Sources: `docs/raw_notes/DEM-016-echarts-tanstack-bi-ui-and-runbook.md`.

Required evidence: L2

Planned verification: `tests/test_echarts_bi_ui_and_runbook.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-016/evidence/NODE-049/artifacts/EVD-001-command.json`.

Result: PASS

### AC03 — Runbook oficial Copilot CLI (`docs/COPILOT-CLI-MIGRATION-RUNBOOK.md`)

Expected: Documento contém o fluxo de 7 etapas, prompt pronto para Copilot CLI, protocolo Windows `BaseContainer` e checklist honesto de pendências de maturidade.

Sources: `docs/raw_notes/DEM-016-echarts-tanstack-bi-ui-and-runbook.md`.

Required evidence: L2

Planned verification: `tests/test_echarts_bi_ui_and_runbook.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-016/evidence/NODE-050/artifacts/EVD-001-command.json`.

Result: PASS

## Actual Change Surface

- `apps/orders_bi_app/package.json`, `apps/orders_bi_app/src/App.tsx`, `apps/orders_bi_app/src/styles.css`, `apps/orders_bi_app/src/components/{EChartCanvas,ExecutiveCharts,LineageDataTable}.tsx`, `apps/orders_bi_app/dist/`
- `src/databricks_factory/powerbi/echarts_codegen.py`, `src/databricks_factory/powerbi/__init__.py`, `scripts/pbi-migration-orchestrator.py`
- `docs/COPILOT-CLI-MIGRATION-RUNBOOK.md`
- `tests/test_echarts_bi_ui_and_runbook.py`

## Delivery Retrospective

### Implementation Summary

Modernizado `apps/orders_bi_app` com Apache ECharts (`echarts`), TanStack Table (`@tanstack/react-table`) e `lucide-react` (3 gráficos dinâmicos interativos com cross-filtering ao clicar, exportação PNG/CSV, busca/ordenação em tabelas, alternador Dark/Light e controles de estado de bookmarks), adicionado codegen `EChartsDashboard.tsx` ao orquestrador Power BI e publicado o runbook operacional `docs/COPILOT-CLI-MIGRATION-RUNBOOK.md`.

### How It Works

`EChartCanvas.tsx` encapsula `echarts.init` + `ResizeObserver` + exportação PNG; `ExecutiveCharts.tsx` renderiza combo Barra+Linha (Receita + Margem %), Donut de pedidos e Ticket Médio horizontal com cross-filtering sincronizado com o estado de país e a `CountryMatrixTable`; `echarts_codegen.py` gera o mesmo padrão ECharts para qualquer `.pbit` migrado mantendo aviso explícito quando `dados.json` não existe.

### Autonomous Decisions

QA visual no navegador identificou e corrigiu dois ajustes finos antes do merge: espaçamento `grid.top: 68` / `nameGap: 16` no combo ECharts e `overflow-wrap: anywhere` na metadados do cartão consolidado BRL.

### Drawbacks and Residual Risks

Playwright E2E automatizado no CI e wheelhouse offline Windows permanecem registrados no checklist de evolução futura do runbook.

### Verification Summary

`tsc --noEmit && vite build` limpo, QA visual e interativo confirmado em `http://127.0.0.1:4189` (0 erros de console, 3 canvases ECharts, cross-filtering BR ↔ ALL, tema Dark/Light, busca TanStack Table), `NODE-048..050` concluídos (`50/50` nós `done`), `IW-015` `VALID`, `pytest` e `ruff` verdes.

## Knowledge Promotion

- Usar `Apache ECharts` + `TanStack Table` como padrão React da fábrica garante visual executivo dinâmico, cross-filtering real e funcionamento 100% compatível tanto em preview local offline quanto em Databricks Apps.
