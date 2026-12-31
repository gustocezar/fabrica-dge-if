---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-017 Módulo Data Show — Vitrine Estilo Netflix de Modelos Financeiros & Seguros (ECharts + Framer Motion + TanStack Table)
description: Deliver the Data Show showcase module across Python catalog/router and React orders_bi_app with 6 animated Finance & Insurance report templates, deterministic agentic intent routing, institutional Apache ECharts visuals (Waterfall, Gauge, Funnel, Radar, Scatter), and Framer Motion transitions.
tags: [intentwise, delivery, data-show, react, echarts, framer-motion, finance, insurance]
timestamp: 2026-12-31T22:05:00Z
---

# Intentwise Delivery Contract

Status: APPROVED

## Intent

Criar o módulo **Data Show**, uma experiência de vitrine estilo Netflix onde o usuário escolhe (ou solicita via intenção agêntica em português) entre **6 modelos sofisticados e animados de Finanças e Seguros** — do executivo simples ao analítico/atuarial avançado — todos renderizados dinamicamente sobre os mesmos dados governados da Unity Catalog Metric View.

## Outcome

Catálogo Python `src/databricks_factory/powerbi/data_show.py` integrado ao `scripts/pbi-universal-engine.py` + módulo React `apps/orders_bi_app/src/components/datashow/` com `framer-motion` e 5 novos gráficos institucionais Apache ECharts, validado em TDD, `tsc --noEmit && vite build`, QA visual no navegador e CI 2/2 verde nos dois repositórios.

## Target Experience

```text
docs/raw_notes/DEM-017-data-show-finance-insurance-gallery.md
  -> .intentwise/ready/IW-016-data-show-finance-insurance-gallery.md (APPROVED)
  -> delivery-graph DEM-017 (REQ-054..056, NODE-051..053)
  -> TDD RED -> GREEN + npm run typecheck && npm run build + Browser Visual QA -> PR #14 CI 2/2 GREEN
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Usuário filtra a vitrine Data Show por categoria/complexidade ou clica em um dos 6 modelos | Transição animada via Framer Motion reorganiza os dados reais na lente selecionada (Boardroom, Waterfall P&L, Funil/Radar Seguros, Torre Operacional, Agêntico ou Auditoria) | Provado em `tests/test_data_show_gallery.py` + QA visual no navegador |
| Usuário digita uma pergunta financeira/seguros na barra agêntica do Data Show | Roteador determinístico seleciona o template ideal, exibe insights calculados sobre os dados ativos (nunca inventados) e mantém transparência de SQL `MEASURE()` | Provado em `tests/test_data_show_gallery.py` |
| Usuário clica em qualquer barra, ponto ou fatia nos gráficos institucionais ECharts | Aplica cross-filtering dinâmico por país preservando 100% das travas de moeda nativa/BRL | Provado em `tests/test_r2_a6_no_mixed_currency_sum.py` + QA visual |

## Experience Rules

- Nunca fabricar métricas ou misturar moedas nativas sem FX; respeitar 100% das travas `mixedCurrencies`/`byCurrency`/`BCB PTAX USD + Frankfurter/BCE MXN`.
- 100% fixtures sintéticas genéricas; zero nomes reais de clientes ou seguradoras; zero publicação no Power BI.
- Todo commit carrega o ID completo `DEM-017`.

## Success Scenario

Catálogo Python + roteador agêntico, módulo React **Data Show** com `framer-motion` e 5 novos gráficos ECharts, build TypeScript/Vite limpo, QA visual no navegador confirmado e CI 2/2 verde nos dois repositórios.

## Consequential Decisions

### D001 — Módulo Data Show (`data_show.py` + `components/datashow/`) sobre ECharts + Framer Motion + TanStack Table

Choice: Adicionar `framer-motion` ao `apps/orders_bi_app`, criar `components/datashow/{dataShowCatalog.ts,DataShowGallery.tsx,FinanceInsuranceCharts.tsx}` e espelhar o catálogo/roteador em `src/databricks_factory/powerbi/data_show.py` e `scripts/pbi-universal-engine.py`.

Rationale: Combina bibliotecas consagradas e amplamente adotadas (ECharts + Framer Motion + TanStack Table) com integridade estrita de camada semântica e funcionamento 100% offline/local ou em Databricks Apps.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-017-data-show-finance-insurance-gallery.md`.

Applicability: `src/databricks_factory/powerbi/data_show.py`, `src/databricks_factory/powerbi/__init__.py`, `scripts/pbi-universal-engine.py`, `apps/orders_bi_app/`, `tests/test_data_show_gallery.py`.

## Constraints

- Preservar compatibilidade retroativa com os 4 IDs legados de `WEB_TEMPLATES_CATALOG` (`mirror`, `executive-clean`, `operational-drilldown`, `dark-databricks`).
- `apps/orders_bi_app` compila com `tsc --noEmit && vite build` sem erros.

## Delivery Strategy Expectations

- TDD RED → GREEN, build Vite, QA visual no navegador, evidências físicas `NODE-051..053` e PR #14 CI 2/2 verde.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** instalar `framer-motion`, criar módulo Data Show Python + React, validar no navegador, abrir PR #14 e mesclar após CI 2/2 verde.
- **Bloqueado:** incluir nomes de clientes/seguradoras reais ou publicar no Power BI.

## Maintainability Expectations

- Paridade exata do módulo Data Show entre `fabrica-dge-if` e `fabrica-edd-converge`.

## Acceptance Criteria

### AC01 — Catálogo Python Data Show e roteador agêntico integrados ao `pbi-universal-engine.py`

Expected: 6 modelos Finance & Insurance registrados em `data_show.py` e `WEB_TEMPLATES_CATALOG` preservando os 4 modelos legados, com roteador PT-BR determinístico validado em TDD.

Sources: `docs/raw_notes/DEM-017-data-show-finance-insurance-gallery.md`.

Required evidence: L2

Planned verification: `tests/test_data_show_gallery.py`.

### AC02 — Vitrine React Data Show com Framer Motion e 5 novos gráficos ECharts Finance/Seguros

Expected: `DataShowGallery.tsx`, `FinanceInsuranceCharts.tsx`, `dataShowCatalog.ts` e `App.tsx` compilam com `tsc --noEmit && vite build` preservando todas as regras de moeda e privacidade.

Sources: `docs/raw_notes/DEM-017-data-show-finance-insurance-gallery.md`.

Required evidence: L2

Planned verification: `tests/test_data_show_gallery.py`.

### AC03 — QA visual e regressão completa verde

Expected: Navegador comprova 0 erros de console, troca animada entre modelos Data Show (Waterfall P&L, Funil/Radar Seguros, Bubble Operacional, Visão Agêntica) e cross-filtering funcional.

Sources: `docs/raw_notes/DEM-017-data-show-finance-insurance-gallery.md`.

Required evidence: L2

Planned verification: `tests/test_data_show_gallery.py`.
