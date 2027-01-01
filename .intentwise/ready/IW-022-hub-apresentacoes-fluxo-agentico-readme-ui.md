---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-023 Central Unificada de Apresentações, Fluxograma Agêntico (DE/DA/AI/FDE), README Moderno e Polimento Visual v5.6.1
description: Create unified presentation hub (00-central-apresentacoes.html + 06-entregaveis-fluxo-agentico-personas.html), animated SVG macro flowchart, persona-oriented README with clickable index, and fix the 4 live UI polish items in Orders BI App and Factory Portal.
tags: [intentwise, delivery, presentations, readme, agentic-flow, ui-polish, v5.6.1]
timestamp: 2027-01-01T17:10:00Z
---

# Intentwise Delivery Contract

Status: APPROVED

## Intent

Unificar todas as apresentações em um hub central navegável com fluxograma agêntico animado e catálogo completo dos 12 entregáveis finais, atualizar o `README.md` com resumo, fluxograma animado/Mermaid, matriz de layers/skills/gates por persona (**Engenheiro de Dados**, **Analista de Dados**, **Engenheiro de IA** e **FDE**) e índice central de arquivos/apresentações, além de corrigir as 4 sobras visuais detectadas no deploy ao vivo da `v5.6.0` no Databricks `dev`.

## Outcome

- Central Unificada `docs/architecture/00-central-apresentacoes.html` (sincronizada em `../apresentacoes/index.html` e exposta no Portal `/apresentacoes/00-central-apresentacoes.html`) com índice central + viewer integrado de todos os decks (`01`–`06` + demo HTML).
- Novo Deck 06 `docs/architecture/06-entregaveis-fluxo-agentico-personas.html` com os 12 entregáveis finais, fluxograma agêntico animado clicável por layer/módulo/skill/gate e guia prático para DE, DA, AI Eng e FDE.
- `README.md` atualizado com resumo executivo honesto (`v5.6.1`), SVG animado `assets/macro-flow-agentic.svg`, fluxograma Mermaid completo, tabela Layers × Módulos × Skills × Quando Usar × Próximo Gate, guia por persona e índice central clicável.
- 4 sobras visuais no `/bi/` e `/` corrigidas (cabeçalho `5 visões` sem `& SEGUROS`, Gauge sem sobreposição nos ticks `0%`/`100%`, Portal `v5.6.1` sem card de seguros nem `Gauge 88%`), recompilado e validado em TDD.

## Target Experience

```text
Usuário / DE / DA / AI Eng / FDE
  -> Abre README.md ou 00-central-apresentacoes.html (ou Portal Databricks Apps)
  -> Explora o Macro Fluxo Agêntico Animado + 12 Entregáveis + Matriz por Persona
  -> Navega com 1 clique para qualquer deck específico (01..06 + Demo HTML)
  -> Usa /bi/ e Portal / sem textos residuais pré-A4 nem sobreposição no Gauge
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Usuário abre `00-central-apresentacoes.html` ou `apresentacoes/index.html` | Exibe índice central, fluxograma animado e viewer integrado com acesso aos decks 01–06 e Demo HTML | Provado em `tests/test_hub_presentations_readme_and_ui_polish.py` |
| DE / DA / AI Eng / FDE seleciona sua persona no Deck 06 ou consulta o `README.md` | Visualiza entregáveis, layers/skills aplicáveis, melhor momento de uso e critério do próximo gate | Provado em `tests/test_hub_presentations_readme_and_ui_polish.py` |
| Usuário abre `/bi/` e `/` no Portal Databricks Apps | Exibe `5 visões analíticas`, `Pedidos & Finanças`, Gauge sem sobreposição, Portal `v5.6.1` sem card de seguros nem `Gauge 88%` | Provado por `tsc --noEmit && vite build`, `pytest` e verificação visual no browser em `dev` |

## Experience Rules

- Manter honestidade factual: nunca declarar "100% validado" em `hml`/`prod`; manter explicitamente marcado o que não foi verificado ao vivo.
- Zero dados pessoais, nomes de empresa/seguradora ou credenciais nos arquivos versionados (`test_privacy_sanitization.py`).
- Todos os links entre `00-central-apresentacoes.html` e decks `01`–`06` devem usar caminhos relativos válidos em `file://`, `apresentacoes/` e `/apresentacoes/` no Portal.

## Success Scenario

Todos os testes TDD novos e existentes passam (`pytest` + `ruff` + `validate-dge-evidences.py` + `validate-factory-flow-gate.py`), PR #19 passa CI `2/2` GREEN nos dois repositórios, `main` fica sincronizada e `fabrica-dge-portal-dev` é atualizado e verificado ao vivo no Databricks `dev`.

## Consequential Decisions

### D001 — Central Unificada com Viewer Integrado + Decks Modulares Preservados

Choice: Criar `00-central-apresentacoes.html` (espelhado em `apresentacoes/index.html`) como apresentação/hub unificado que incorpora o índice central, fluxograma agêntico animado e um viewer `<iframe>` com troca instantânea entre os decks específicos (`01`–`06` + demo HTML) e abertura em tela cheia.

Rationale: Unifica a entrada em um único link/arquivo (como solicitado pelo usuário) sem quebrar links existentes nem a modularidade/testes dos decks individuais.

Evidence basis: user-request

Sources: `docs/raw_notes/DEM-023-hub-apresentacoes-fluxo-agentico-readme-ui.md`.

Applicability: `docs/architecture/`, `../apresentacoes/`, `README.md`, `apps/factory_portal/`.

## Constraints

- Não alterar `docs/GENIE-PARITY-PROOF.json` nem tags históricas (`v5.0.0`..`v5.6.0`).
- Não enfraquecer nem remover asserções sem substituí-las por cobertura equivalente ou mais forte.

## Delivery Strategy Expectations

- Governança registrada antes do código (`DEM-023`/`IW-022` no DGE-IF e Task-Spec Tier 1 no EDD), implementação com TDD, PR #19 com CI `2/2` GREEN, merge e deploy em `dev`.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: DEFERRED

## Agent Autonomy

- **Permitido:** implementar, validar em TDD/CI, abrir PR #19, fazer merge após CI verde e reimplantar `fabrica-dge-portal-dev` em `dev` (`dbx-workshop`) conforme pedido explícito do usuário.
- **Bloqueado:** alterar `hml`/`prod` ou `docs/GENIE-PARITY-PROOF.json`.

## Maintainability Expectations

- Manter `fabrica-dge-if`, `fabrica-edd-converge` e `../apresentacoes/` 100% sincronizados e limpos em UTF-8 sem mojibake.

## Acceptance Criteria

### AC01 — Central Unificada de Apresentações e Novo Deck 06 (Entregáveis + Fluxo Agêntico + Personas)

Expected: `00-central-apresentacoes.html` (sincronizado com `apresentacoes/index.html`) e `06-entregaveis-fluxo-agentico-personas.html` presentes em ambos os repos, UTF-8 sem mojibake, cobrindo os 12 entregáveis, fluxograma agêntico animado (layers/módulos/skills/gates) e as 4 personas (DE, DA, AI Eng, FDE).

Sources: `docs/raw_notes/DEM-023-hub-apresentacoes-fluxo-agentico-readme-ui.md`.

Required evidence: L2

Observed evidence: NONE

Result: UNPROVEN

Planned verification: `tests/test_hub_presentations_readme_and_ui_polish.py`.

### AC02 — README Moderno com Fluxograma Animado/Mermaid, Matriz de Gates/Personas e Índice Central

Expected: `README.md` nos dois repositórios com resumo executivo `v5.6.1`, SVG animado `assets/macro-flow-agentic.svg`, fluxograma Mermaid agêntico, matriz Layers/Módulos/Skills/Quando Usar/Próximo Gate, guia por persona (DE/DA/AI/FDE) e índice clicável para arquivos e apresentações.

Sources: `docs/raw_notes/DEM-023-hub-apresentacoes-fluxo-agentico-readme-ui.md`.

Required evidence: L2

Observed evidence: NONE

Result: UNPROVEN

Planned verification: `tests/test_hub_presentations_readme_and_ui_polish.py`.

### AC03 — Correção das 4 Sobras Visuais no `/bi/` e Portal + Deploy Verificado em `dev`

Expected: `/bi/` sem `& SEGUROS` nem `6 visões`, Gauge sem sobreposição nos ticks `0%`/`100%`, Portal em `v5.6.1` sem card de seguros nem `Gauge 88%` e servindo a Central Unificada; `tsc --noEmit && vite build` limpo e deploy verificado ao vivo no `fabrica-dge-portal-dev`.

Sources: `docs/raw_notes/DEM-023-hub-apresentacoes-fluxo-agentico-readme-ui.md`.

Required evidence: L2

Observed evidence: NONE

Result: UNPROVEN

Planned verification: `tests/test_hub_presentations_readme_and_ui_polish.py` + `tests/test_v550_release_maturity.py`.
