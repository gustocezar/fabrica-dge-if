---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-014 Bloco 3 (P1/P2) — Fidelidade de UI HTML/React (Slicers Simultâneos, Bookmarks, Matriz/Paginação >50k e Preview HTTP UTF-8)
description: Implement Block 3 (P1/P2) UI fidelity and local preview hardening for HTML/React Power BI replicas: combinable slicers with editable date ranges, bookmark state toggles and dynamic field selectors, hierarchical matrix subtotals with >50k pagination and missing-data guard, and UTF-8 loopback HTTP preview server with revision index and anti-mojibake validation.
tags: [intentwise, delivery, powerbi, ui, html, react, bookmarks, matrix, utf8, preview]
timestamp: 2026-12-31T19:55:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Elevar a fidelidade interativa e a confiabilidade operacional das réplicas HTML/React geradas pela fábrica, eliminando filtros mutuamente exclusivos, datas travadas, bookmarks convertidos em páginas falsas, ausência de subtotais/paginação >50k linhas, links `file://` frágeis e corrupção de acentuação (mojibake) no Windows.

## Outcome

Quatro módulos P2 em `src/databricks_factory/powerbi/` (`interactive_filters.py`, `bookmark_controller.py`, `matrix_pagination.py`, `preview_server.py`) e a CLI `scripts/pbi-preview-server.py`, validados em TDD RED → GREEN sobre fixtures sintéticas genéricas.

## Target Experience

```text
docs/raw_notes/DEM-014-p2-pbi-ui-slicers-bookmarks-matrix-preview.md
  -> .intentwise/ready/IW-013-p2-pbi-ui-slicers-bookmarks-matrix-preview.md (APPROVED)
  -> delivery-graph DEM-014 (REQ-044..047, NODE-041..044)
  -> TDD RED -> GREEN em P2.1, P2.2, P2.3, P2.4 -> PR #11 CI 2/2 GREEN
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Usuário seleciona slicer A e depois slicer B, e altera datas iniciais (P2.1) | Ambos os slicers permanecem ativos simultaneamente; datas são editáveis com reset ao padrão inicial e bloqueio de intervalo invertido | Provado em `tests/test_p2_1_interactive_filters.py` |
| Usuário ativa bookmark ou altera seletor de campo dinâmico (P2.2) | Controles de estado alternam visuais visíveis/ocultos na mesma página (sem criar página extra) e atualizam o campo ativo do visual | Provado em `tests/test_p2_2_bookmark_and_field_selector.py` |
| Matriz hierárquica expande/recolhe níveis, dataset ultrapassa 50k linhas ou `dados.json` não existe (P2.3) | Subtotais e total geral permanecem exatos; excesso >50k sinaliza `requires_server_pagination=True` sem truncamento silencioso; ausência de `dados.json` exibe aviso explícito de não homologado | Provado em `tests/test_p2_3_matrix_pagination_and_data_guard.py` |
| Pré-visualização servida localmente ou arquivo contém mojibake CP1252/UTF-8 (P2.4) | Servidor sobe em `127.0.0.1` com `charset=utf-8` e HTTP 200 confirmado; índice lista revisões por hash/data/versão (zero `file://`); validador bloqueia mojibake | Provado em `tests/test_p2_4_utf8_preview_server.py` |

## Experience Rules

- 100% fixtures sintéticas genéricas; zero nomes reais de clientes, relatórios, tabelas ou caminhos corporativos.
- Nunca publicar ou alterar relatórios no Power BI.
- Todo commit carrega o ID completo `DEM-014`.

## Success Scenario

Todos os 4 módulos (`P2.1`–`P2.4`) provados em TDD RED → GREEN, `NODE-041..044` concluídos com evidências físicas reexecutáveis e GitHub Actions 2/2 verde nos dois repositórios.

## Consequential Decisions

### D001 — Módulos dedicados de fidelidade UI e preview UTF-8 em `src/databricks_factory/powerbi/`

Choice: Isolar `interactive_filters.py`, `bookmark_controller.py`, `matrix_pagination.py` e `preview_server.py` em `src/databricks_factory/powerbi/`, expondo a CLI `scripts/pbi-preview-server.py`.

Rationale: Garante testabilidade determinística de comportamento de filtros, bookmarks, subtotais hierárquicos, paginação >50k e servidor HTTP loopback UTF-8 sem acoplar ao navegador.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-014-p2-pbi-ui-slicers-bookmarks-matrix-preview.md`.

Applicability: `src/databricks_factory/powerbi/`, `scripts/pbi-preview-server.py`, `tests/test_p2_*.py`.

## Constraints

- Servidor local DEVE vincular exclusivamente a `127.0.0.1` (nunca `0.0.0.0`).
- Zero links `file://` no índice de revisões; 100% UTF-8 explícito.
- Zero dados pessoais/corporativos; `test_privacy_sanitization.py` verde.

## Delivery Strategy Expectations

- TDD RED → GREEN para cada item (`P2.1`–`P2.4`), evidências físicas `NODE-041..044` e PR #11 validado no CI.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** implementar P2.1–P2.4 em TDD, gravar evidências DGE/EDD, abrir PR #11 e mesclar após CI 2/2 verde.
- **Bloqueado:** incluir nomes/dados reais de clientes ou publicar no Power BI.

## Maintainability Expectations

- Paridade exata de `src/databricks_factory/powerbi/`, `scripts/pbi-preview-server.py` e `tests/test_p2_*.py` entre `fabrica-dge-if` e `fabrica-edd-converge`.

## Acceptance Criteria

### AC01 — Filtros simultâneos e datas editáveis (P2.1)

Expected: Múltiplos slicers combinam sem limpar anteriores; datas iniciais são editáveis com reset e emissão HTML/TSX sem restrição de filtro único.

Sources: `docs/raw_notes/DEM-014-p2-pbi-ui-slicers-bookmarks-matrix-preview.md`.

Required evidence: L2

Planned verification: `tests/test_p2_1_interactive_filters.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-014/evidence/NODE-041/artifacts/EVD-001-command.json`.

Result: PASS

### AC02 — Bookmarks como controles de estado e seletor de campos dinâmicos (P2.2)

Expected: Bookmarks controlam visibilidade na página original sem criar abas/páginas falsas; seletores dinâmicos trocam o campo ativo.

Sources: `docs/raw_notes/DEM-014-p2-pbi-ui-slicers-bookmarks-matrix-preview.md`.

Required evidence: L2

Planned verification: `tests/test_p2_2_bookmark_and_field_selector.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-014/evidence/NODE-042/artifacts/EVD-001-command.json`.

Result: PASS

### AC03 — Matriz hierárquica, paginação >50k e guarda de `dados.json` (P2.3)

Expected: Subtotais e expandir/recolher preservam totais; >50k linhas sinaliza paginação explícita sem truncamento silencioso; ausência de `dados.json` bloqueia exibição como homologado.

Sources: `docs/raw_notes/DEM-014-p2-pbi-ui-slicers-bookmarks-matrix-preview.md`.

Required evidence: L2

Planned verification: `tests/test_p2_3_matrix_pagination_and_data_guard.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-014/evidence/NODE-043/artifacts/EVD-001-command.json`.

Result: PASS

### AC04 — Preview HTTP UTF-8 em `127.0.0.1`, índice de revisões e guarda anti-mojibake (P2.4)

Expected: Servidor HTTP local responde 200 em `127.0.0.1` com `charset=utf-8`, gera índice por hash/data sem `file://` e detecta mojibake.

Sources: `docs/raw_notes/DEM-014-p2-pbi-ui-slicers-bookmarks-matrix-preview.md`.

Required evidence: L2

Planned verification: `tests/test_p2_4_utf8_preview_server.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-014/evidence/NODE-044/artifacts/EVD-001-command.json`.

Result: PASS

## Actual Change Surface

- `src/databricks_factory/powerbi/__init__.py`, `interactive_filters.py`, `bookmark_controller.py`, `matrix_pagination.py`, `preview_server.py`
- `scripts/pbi-preview-server.py`
- `tests/test_p2_1_interactive_filters.py`, `tests/test_p2_2_bookmark_and_field_selector.py`, `tests/test_p2_3_matrix_pagination_and_data_guard.py`, `tests/test_p2_4_utf8_preview_server.py`

## Delivery Retrospective

### Implementation Summary

Entregues as 4 capacidades P1/P2 do Bloco 3 em TDD (RED → GREEN): filtros simultâneos e datas editáveis com reset (`interactive_filters.py`), bookmarks como controles de estado e seletores dinâmicos de campo (`bookmark_controller.py`), matriz hierárquica com subtotais/expandir-recolher + paginação explícita >50k linhas + guarda de ausência de `dados.json` (`matrix_pagination.py`), e servidor HTTP local `127.0.0.1` UTF-8 + índice de revisões por hash + validador anti-mojibake (`preview_server.py` e `scripts/pbi-preview-server.py`).

### How It Works

Cada componente encapsula estado determinístico e geração HTML/React TSX segura, bloqueando anti-padrões recorrentes (filtro único exclusivo, datas fixas, páginas falsas para bookmarks, truncamento silencioso >50k, links `file://`, bind `0.0.0.0` e mojibake CP1252).

### Autonomous Decisions

Fixtures 100% sintéticas e genéricas; zero dados ou nomes reais de relatórios de terceiros; `delivery-graph/view/index.html` sanitizado contra caminhos locais.

### Drawbacks and Residual Risks

Todos os 3 blocos (P0, P1 e P1/P2) estão integrados no núcleo da fábrica; validação visual final por relatório real depende apenas da execução em ambiente corporativo autorizado com `dados.json` consultado e captura de referência do Power BI Desktop.

### Verification Summary

`NODE-041..044` concluídos (`44/44` nós `done`), `IW-013` `VALID` em `completed/`, `validate-dge-evidences.py --demand DEM-014 --rerun`, `validate-factory-flow-gate.py --base main`, `pytest` e `ruff` verdes.

## Knowledge Promotion

- Nunca renderizar bookmarks como páginas falsas nem impor filtro único excludente; manter estado multi-slicer e visibilidade por bookmark na página original.
- Sempre servir pré-visualizações por HTTP loopback (`127.0.0.1`) com cabeçalho `charset=utf-8` e validar ausência de mojibake CP1252 em artefatos gerados.
