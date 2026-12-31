---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-018 Polimento de Usabilidade para Usuário Novo no Painel Executivo & Data Show
description: Resolve all 13 first-time user UX findings across apps/orders_bi_app (above-the-fold KPIs, compact default Data Show with all 6 model pills, empty states, agentic prompt feedback/scroll, filtered table totals, light-theme contrast, clipboard feedback, and chart ARIA labels).
tags: [intentwise, delivery, ux, usability, data-show, react, accessibility]
timestamp: 2026-12-31T22:40:00Z
---

# Intentwise Delivery Contract

Status: APPROVED

## Intent

Eliminar todas as fricções de usabilidade identificadas na jornada de usuário novo do painel **Orders Executive — Data Show**, garantindo leitura imediata acima da dobra em telas 1280×800, linguagem executiva clara, zero becos sem saída em filtros e acessibilidade completa em tema Claro e Escuro.

## Outcome

Componentes React atualizados (`App.tsx`, `styles.css`, `DataShowGallery.tsx`, `EChartCanvas.tsx`, `LineageDataTable.tsx`) com testes TDD (`tests/test_datashow_first_time_ux.py`), build TypeScript/Vite limpo e revalidação de ponta a ponta no navegador.

## Target Experience

```text
docs/raw_notes/DEM-018-datashow-first-time-ux-polish.md
  -> .intentwise/ready/IW-017-datashow-first-time-ux-polish.md (APPROVED)
  -> delivery-graph DEM-018 (REQ-057..058, NODE-054..055)
  -> TDD RED -> GREEN + vite build + Revalidação UX no navegador -> PR #15 CI 2/2 GREEN
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Usuário novo abre o painel em 1280×800 | Data Show inicia compacto com seletor rápido dos 6 modelos, dica dispensável e KPIs + topo dos gráficos visíveis acima da dobra | Provado em `tests/test_datashow_first_time_ux.py` + revalidação UX no navegador |
| Usuário combina filtros incompatíveis no Data Show ou `MX` + `2025` nos dados | Estado vazio claro com botão de recuperação imediata visível sem rolagem | Provado em `tests/test_datashow_first_time_ux.py` + revalidação UX |
| Usuário filtra a Matriz por `"BR"` ou copia o SQL em Tema Claro | Total da matriz recalcula para linhas filtradas (`Total filtrado`), botão `"Copiar SQL"` confirma `"Copiado!"` e badges/SQL mantêm contraste nítido | Provado em `tests/test_datashow_first_time_ux.py` + revalidação UX |

## Experience Rules

- Preservar 100% das travas de moeda (`mixedCurrencies`, `byCurrency`, `BCB PTAX USD + Frankfurter/BCE MXN`, zero `(R$)` multi-país) e privacidade.
- Zero publicação no Power BI e zero dados corporativos reais.

## Success Scenario

Todas as 13 fricções da auditoria de usuário novo resolvidas, comprovadas por TDD e revalidação em navegador real (0 erros de console), com PR #15 aberto e pronto nos dois repositórios.

## Consequential Decisions

### D001 — Data Show compacto por padrão com seletor unificado dos 6 modelos

Choice: Iniciar o Data Show em modo compacto exibindo pílulas rápidas para todos os 6 modelos (removendo a barra duplicada/incompleta de 4 botões do toolbar) e botão para expandir a vitrine completa + barra agêntica sob demanda.

Rationale: Garante que KPIs e gráficos fiquem imediatamente visíveis acima da dobra em notebooks 1280×800, elimina navegação duplicada e dá acesso de 1 clique a Seguros e Visão Agêntica desde o primeiro segundo.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-018-datashow-first-time-ux-polish.md`.

Applicability: `apps/orders_bi_app/src/`.

## Constraints

- Preservar compatibilidade total com `tests/test_data_show_gallery.py`, `tests/test_echarts_bi_ui_and_runbook.py`, `tests/test_r2_a6_no_mixed_currency_sum.py` e `tests/test_r3_a2_mxn_fail_closed_and_fx_labels.py`.

## Delivery Strategy Expectations

- TDD RED → GREEN, `npm run typecheck && npm run build`, revalidação UX no navegador, evidências físicas e PR #15.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** corrigir as fricções de UX no `apps/orders_bi_app`, revalidar no navegador e abrir PR #15 nos dois repositórios.
- **Bloqueado:** publicar no Power BI ou alterar `docs/GENIE-PARITY-PROOF.json`.

## Maintainability Expectations

- Paridade exata de UX entre `fabrica-dge-if` e `fabrica-edd-converge`.

## Acceptance Criteria

### AC01 — Fricções de galeria, tabela filtrada e acessibilidade de gráficos corrigidas

Expected: `DataShowGallery.tsx` (inicia compacto com 6 pílulas, empty state de filtros, validação de prompt vazio/fallback e botão limpar), `LineageDataTable.tsx` (total filtrado e botão `"Exportar CSV"`) e `EChartCanvas.tsx` (`role="img"` + `aria-label`) validados por TDD.

Sources: `docs/raw_notes/DEM-018-datashow-first-time-ux-polish.md`.

Required evidence: L2

Planned verification: `tests/test_datashow_first_time_ux.py`.

### AC02 — Above-the-fold 1280×800, estado vazio visível, contraste Tema Claro e cópia de SQL

Expected: `App.tsx` e `styles.css` mantêm KPIs acima da dobra, estado vazio `MX/2025` no topo, feedback `"Copiado!"` garantido, banner de demo sem duplicação e contraste nítido em Tema Claro, comprovados por build Vite, TDD e revalidação no navegador.

Sources: `docs/raw_notes/DEM-018-datashow-first-time-ux-polish.md`.

Required evidence: L2

Planned verification: `tests/test_datashow_first_time_ux.py`.
