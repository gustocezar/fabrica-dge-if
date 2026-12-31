---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-018 Polimento de Usabilidade para Usuário Novo no Painel Executivo & Data Show
description: Resolve all 13 first-time user UX findings across apps/orders_bi_app (above-the-fold KPIs, compact default Data Show with all 6 model pills, empty states, agentic prompt feedback/scroll, filtered table totals, light-theme contrast, clipboard feedback, and chart ARIA labels).
tags: [intentwise, delivery, ux, usability, data-show, react, accessibility]
timestamp: 2026-12-31T22:45:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Eliminar todas as fricções de usabilidade identificadas na jornada de usuário novo do painel **Orders Executive — Data Show**, garantindo leitura imediata acima da dobra em telas 1280×800, linguagem executiva clara, zero becos sem saída em filtros e acessibilidade completa em tema Claro e Escuro.

## Outcome

Componentes React atualizados (`App.tsx`, `styles.css`, `DataShowGallery.tsx`, `EChartCanvas.tsx`, `LineageDataTable.tsx`) com testes TDD (`tests/test_datashow_first_time_ux.py`), build TypeScript/Vite limpo e revalidação de ponta a ponta no navegador (0 erros de console).

## Target Experience

```text
docs/raw_notes/DEM-018-datashow-first-time-ux-polish.md
  -> .intentwise/ready/IW-017-datashow-first-time-ux-polish.md (APPROVED)
  -> delivery-graph DEM-018 (REQ-057..058, NODE-054..055)
  -> TDD RED -> GREEN + vite build + Revalidação UX no navegador -> PR #15
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Usuário novo abre o painel em 1280×800 | Data Show inicia compacto com seletor rápido dos 6 modelos, dica dispensável e KPIs (`y=474`) + topo do palco (`y=696`) visíveis acima da dobra | Provado em `tests/test_datashow_first_time_ux.py` + revalidação UX no navegador |
| Usuário combina filtros incompatíveis no Data Show ou `MX` + `2025` nos dados | Estado vazio claro com botão de recuperação imediata visível sem rolagem (`y=288.7`) | Provado em `tests/test_datashow_first_time_ux.py` + revalidação UX |
| Usuário filtra a Matriz por `"BR"` ou copia o SQL em Tema Claro | Total da matriz recalcula para linhas filtradas (`Total filtrado = 2.600`), botão `"Copiar SQL"` confirma `"Copiado!"` e badges/SQL mantêm contraste nítido | Provado em `tests/test_datashow_first_time_ux.py` + revalidação UX |

## Experience Rules

- Preservar 100% das travas de moeda (`mixedCurrencies`, `byCurrency`, `BCB PTAX USD + Frankfurter/BCE MXN`, zero `(R$)` multi-país) e privacidade.
- Zero publicação no Power BI e zero dados corporativos reais.

## Success Scenario

Todas as 13 fricções da auditoria de usuário novo resolvidas, comprovadas por TDD e revalidação em navegador real (0 erros de console), com PR #15 aberto nos dois repositórios.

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

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-018/evidence/NODE-054/evidence.json` (pytest `tests/test_datashow_first_time_ux.py tests/test_data_show_gallery.py` exit 0 + revalidação UX no navegador).

Result: PASS

### AC02 — Above-the-fold 1280×800, estado vazio visível, contraste Tema Claro e cópia de SQL

Expected: `App.tsx` e `styles.css` mantêm KPIs acima da dobra, estado vazio `MX/2025` no topo, feedback `"Copiado!"` garantido, banner de demo sem duplicação e contraste nítido em Tema Claro, comprovados por build Vite, TDD e revalidação no navegador.

Sources: `docs/raw_notes/DEM-018-datashow-first-time-ux-polish.md`.

Required evidence: L2

Planned verification: `tests/test_datashow_first_time_ux.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-018/evidence/NODE-055/evidence.json` (pytest `tests/test_datashow_first_time_ux.py tests/test_r2_a6_no_mixed_currency_sum.py tests/test_privacy_sanitization.py` exit 0 + `npm run typecheck && npm run build` + revalidação UX 1280×800).

Result: PASS

## Actual Change Surface

- `apps/orders_bi_app/src/components/datashow/DataShowGallery.tsx`: inicia compacto com seletor rápido dos 6 modelos, empty state de filtros incompatíveis com reset, feedback para envio vazio e fallback genérico, botão limpar (`×`) e rolagem suave ao palco.
- `apps/orders_bi_app/src/components/LineageDataTable.tsx`: total da matriz calculado sobre linhas filtradas (`Total filtrado`), linha de busca vazia e rótulo `"Exportar CSV"`.
- `apps/orders_bi_app/src/components/EChartCanvas.tsx`: adiciona `role="img"` e `aria-label` descritivo em todos os gráficos.
- `apps/orders_bi_app/src/App.tsx`: remove atalhos duplicados do toolbar, exibe estado vazio global acima do Data Show, adiciona dica rápida dispensável, deduplica aviso de demonstração, adiciona suporte de teclado/ARIA aos KPIs clicáveis e helper resiliente `copySqlText`.
- `apps/orders_bi_app/src/styles.css` + `apps/orders_bi_app/dist/`: variáveis `--code-bg/--code-text/--code-border` e contraste refinado para Tema Claro + ajuste compacto above-the-fold.
- `tests/test_datashow_first_time_ux.py`: 4 testes TDD cobrindo todas as correções de usabilidade.

## Delivery Retrospective

### Implementation Summary

Corrigidas todas as 13 fricções mapeadas pela auditoria de usabilidade como usuário novo em `1280×800`, `390×844` e temas Claro/Escuro.

### How It Works

O painel abre com o Data Show em barra compacta contendo todos os 6 modelos (mantendo KPIs em `y=474` e o topo dos gráficos em `y=696`), estado vazio global acima da galeria (`y=288.7`), recuperação em 1 clique para filtros incompatíveis, total filtrado em tempo real na matriz e feedback imediato em cópia de SQL e prompts agênticos.

### Autonomous Decisions

Removida a barra duplicada de 4 botões do toolbar para centralizar todos os 6 modelos na faixa compacta única do Data Show, eliminando redundância e dando acesso direto a Seguros e Visão Agêntica.

### Drawbacks and Residual Risks

Ao reenviar exatamente o mesmo prompt quando o modelo de destino já está ativo, a página não força nova rolagem; caso o usuário queira subir/descer, o banner de status confirma o modelo ativo.

### Verification Summary

- `npm run typecheck && npm run build && node server/index.mjs --smoke`: PASS.
- `tests/test_datashow_first_time_ux.py` + suíte regressiva: 18/18 passed + `ruff` limpo.
- Revalidação UX em navegador real (`1280×800`, Dark/Light): 7/7 blocos verificados com 0 erros de console.

## Knowledge Promotion

- **Padrão reutilizável:** Em dashboards com galeria de templates, iniciar a vitrine em modo compacto (faixa de pílulas de 1 linha) preserva a primeira dobra para KPIs e gráficos enquanto mantém a descoberta completa a 1 clique.
