---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-017 Módulo Data Show — Vitrine Estilo Netflix de Modelos Financeiros & Seguros (ECharts + Framer Motion + TanStack Table)
description: Deliver the Data Show showcase module across Python catalog/router and React orders_bi_app with 6 animated Finance & Insurance report templates, deterministic agentic intent routing, institutional Apache ECharts visuals (Waterfall, Gauge, Funnel, Radar, Scatter), and Framer Motion transitions.
tags: [intentwise, delivery, data-show, react, echarts, framer-motion, finance, insurance]
timestamp: 2026-12-31T22:10:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Criar o módulo **Data Show**, uma experiência de vitrine estilo Netflix onde o usuário escolhe (ou solicita via intenção agêntica em português) entre **6 modelos sofisticados e animados de Finanças e Seguros** — do executivo simples ao analítico/atuarial avançado — todos renderizados dinamicamente sobre os mesmos dados governados da Unity Catalog Metric View.

## Outcome

Catálogo Python `src/databricks_factory/powerbi/data_show.py` integrado ao `scripts/pbi-universal-engine.py` + módulo React `apps/orders_bi_app/src/components/datashow/` com `framer-motion` e 5 novos gráficos institucionais Apache ECharts, validado em TDD, `tsc --noEmit && vite build`, QA visual no navegador e suíte completa de testes.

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

Catálogo Python + roteador agêntico, módulo React **Data Show** com `framer-motion` e 5 novos gráficos ECharts, build TypeScript/Vite limpo, QA visual no navegador confirmado (0 erros de console) e regressão completa verde (302/302).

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

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-017/evidence/NODE-051/evidence.json` (pytest `tests/test_data_show_gallery.py tests/test_pbi_universal_engine.py` exit 0).

Result: PASS

### AC02 — Vitrine React Data Show com Framer Motion e 5 novos gráficos ECharts Finance/Seguros

Expected: `DataShowGallery.tsx`, `FinanceInsuranceCharts.tsx`, `dataShowCatalog.ts` e `App.tsx` compilam com `tsc --noEmit && vite build` preservando todas as regras de moeda e privacidade.

Sources: `docs/raw_notes/DEM-017-data-show-finance-insurance-gallery.md`.

Required evidence: L2

Planned verification: `tests/test_data_show_gallery.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-017/evidence/NODE-052/evidence.json` (`npm run typecheck && npm run build && node server/index.mjs --smoke` + pytest `tests/test_data_show_gallery.py tests/test_r2_a6_no_mixed_currency_sum.py` exit 0).

Result: PASS

### AC03 — QA visual e regressão completa verde

Expected: Navegador comprova 0 erros de console, troca animada entre modelos Data Show (Waterfall P&L, Funil/Radar Seguros, Bubble Operacional, Visão Agêntica) e cross-filtering funcional.

Sources: `docs/raw_notes/DEM-017-data-show-finance-insurance-gallery.md`.

Required evidence: L2

Planned verification: `tests/test_data_show_gallery.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-017/evidence/NODE-053/evidence.json` (pytest 302/302 passed + Browser QA em `http://127.0.0.1:4189` com 0 erros de console e 6 modelos validados).

Result: PASS

## Actual Change Surface

- `src/databricks_factory/powerbi/data_show.py` (novo): catálogo `DATA_SHOW_CATALOG` (6 modelos Finance & Insurance), `list_data_show_templates` e roteador determinístico PT-BR `route_agentic_intent`.
- `src/databricks_factory/powerbi/__init__.py`: exporta `DATA_SHOW_CATALOG`, `list_data_show_templates` e `route_agentic_intent`.
- `scripts/pbi-universal-engine.py`: registra os 6 modelos Data Show em `WEB_TEMPLATES_CATALOG` preservando os 4 IDs legados.
- `apps/orders_bi_app/package.json`: adiciona `framer-motion`.
- `apps/orders_bi_app/src/components/datashow/{dataShowCatalog.ts,DataShowGallery.tsx,FinanceInsuranceCharts.tsx}` (novos): vitrine animada estilo Netflix, roteador agêntico PT-BR, insights calculados sem alucinação e 5 gráficos Apache ECharts (`FinanceWaterfallChart`, `MarginGaugeChart`, `InsuranceFunnelChart`, `InsuranceRadarChart`, `OperationalScatterChart`).
- `apps/orders_bi_app/src/{App.tsx,styles.css}` + `apps/orders_bi_app/dist/`: integra `<DataShowGallery />` e `<AnimatePresence>` preservando 100% das travas cambiais (`mixedCurrencies`, `byCurrency`, `BCB PTAX USD + Frankfurter/BCE MXN`, zero `(R$)`).
- `tests/test_data_show_gallery.py`: 4 testes TDD cobrindo catálogo Python, roteador agêntico, retrocompatibilidade em `pbi-universal-engine.py` e invariantes React/Framer Motion/ECharts.

## Delivery Retrospective

### Implementation Summary

Implementado o módulo **Data Show** (catálogo Python `data_show.py` + integração em `pbi-universal-engine.py` + vitrine React Netflix em `apps/orders_bi_app/src/components/datashow/` com `framer-motion` e 5 novos gráficos Apache ECharts para Finanças & Seguros).

### How It Works

O usuário escolhe qualquer um dos 6 modelos na prateleira animada **Data Show** (filtrável por nicho e complexidade) ou descreve sua necessidade em português na barra agêntica; `resolveAgenticDataShow` seleciona o layout ideal, `computeFinancialInsights` deriva insights apenas dos dados reais retornados pela Unity Catalog Metric View, e `AnimatePresence` + `EChartCanvas` renderizam os gráficos preservando todas as travas de moeda e cross-filtering.

### Autonomous Decisions

Ajustados `interval: 0` + rótulo conciso `"Descontos"` no Waterfall ECharts, `minSize: '38%'` no Funil e `splitNumber: 4` no Scatter após inspeção visual real no navegador.

### Drawbacks and Residual Risks

O bundle JS com `echarts` + `framer-motion` gera aviso informativo do Vite (>500 kB); code-splitting com `React.lazy` pode ser aplicado em rodada futura sem impacto funcional.

### Verification Summary

- `npm run typecheck && npm run build && node server/index.mjs --smoke`: PASS.
- `PYTHONPATH=src .venv/bin/python -m pytest -q`: 302/302 passed.
- QA visual em navegador real (`http://127.0.0.1:4189`): 0 erros de console/página, 6 cards, filtros, barra agêntica, Waterfall/Gauge/Funnel/Radar/Scatter e tema Dark/Light validados.
- `dge done NODE-051..053` + `dge validate`: 53/53 nodes done.

## Knowledge Promotion

- **Padrão reutilizável:** Sempre definir `interval: 0` em eixos categóricos curtos de Waterfall ECharts e `minSize >= 36%` em Funil com textos internos para garantir legibilidade em cards 2-colunas.
