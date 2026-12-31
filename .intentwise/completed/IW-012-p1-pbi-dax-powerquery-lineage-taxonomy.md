---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-013 Bloco 2 (P1) — Tradutor DAX Multi-Tabela, Power Query M Dinâmico, Linhagem Tipada e Taxonomia de Homologação
description: Implement Block 2 (P1) semantic hardening for multi-table Power BI migrations: VAR/virtual-table-aware DAX translator with relationship diagnostics, dynamic Power Query M calendar engine, report-to-model reference validator with typed lineage, and unified anti-false-positive homologation taxonomy.
tags: [intentwise, delivery, powerbi, dax, powerquery, lineage, homologation, p1]
timestamp: 2026-12-31T18:20:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Endurecer a camada semântica de migração Power BI da fábrica para eliminar falsos positivos, aproximações silenciosas e erros de tradução em modelos multi-tabela reais: resolução de variáveis/tabelas virtuais (`VAR`), diagnósticos fiéis de M:N e bidirecionalidade, Power Query M de calendário dinâmico, validação estrita de referências relatório ↔ modelo com linhagem tipada e taxonomia única de homologação.

## Outcome

Quatro módulos P1 puros em `src/databricks_factory/powerbi/` (`dax_translator.py`, `powerquery_m.py`, `lineage_validator.py`, `homologation_taxonomy.py`), integrados em `scripts/pbi-dax-homologator.py` e validados por suítes TDD RED → GREEN sobre fixtures sintéticas multi-tabela, mantendo 100% dos testes existentes verdes.

## Target Experience

```text
docs/raw_notes/DEM-013-p1-pbi-dax-powerquery-lineage-taxonomy.md
  -> .intentwise/ready/IW-012-p1-pbi-dax-powerquery-lineage-taxonomy.md (APPROVED)
  -> delivery-graph DEM-013 (REQ-040..043, NODE-037..040)
  -> TDD RED -> GREEN em P1.1, P1.2, P1.3, P1.4 -> PR #10 CI 2/2 GREEN
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Medida DAX usa `VAR` tabular, `USERELATIONSHIP`, `TREATAS`, `ISINSCOPE`, Top N ou toca relação M:N / bidirecional (P1.1) | Traduz SQL seguro com `JOIN`/`HAVING`/`QUALIFY` quando determinístico; bloqueia com `MANY_TO_MANY_BLOCKED`, `BIDIRECTIONAL_AMBIGUOUS` ou `TREATAS_MULTICOLUMN_UNSUPPORTED` sem aproximação silenciosa; nunca confunde `VAR` com tabela física ausente | Provado em `tests/test_p1_1_multitable_dax_translator.py` |
| Expressão Power Query M filtra `[Date] <= Date.From(DateTime.LocalNow())` e deriva colunas via `Table.AddColumn` (P1.2) | Avalia contra `reference_now` sem data fixa arbitrária, gera SQL `CURRENT_DATE()` + colunas derivadas tipadas e marca passos não suportados como `pending` | Provado em `tests/test_p1_2_powerquery_m_calendar.py` |
| Visual referencia coluna/medida ausente no modelo ou tabela calculada/externa (P1.3) | Validador bloqueia com `MISSING_COLUMN`/`MISSING_MEASURE` sem substituição fuzzy; grafo de linhagem rotula cada aresta como `confirmed`/`inferred`/`unknown` e bloqueia `can_homologate` quando não for 100% `confirmed` | Provado em `tests/test_p1_3_reference_validator_and_lineage.py` |
| Relatório tenta marcar KPI como homologado sem referência do Power BI Desktop, com filtro diferente, truncado ou linhagem inferida (P1.4) | Taxonomia impede `HOMOLOGATED`, classifica exatamente em `PENDING`/`TRANSLATED`/`EXECUTED`/`COMPARED`/`DIVERGENT` com `blocking_reasons[]` e mantém denominador único na matriz de cobertura | Provado em `tests/test_p1_4_homologation_taxonomy.py` |

## Experience Rules

- 100% fixtures sintéticas genéricas; zero nomes reais de clientes, relatórios, tabelas ou caminhos corporativos.
- Nunca publicar ou alterar relatórios no Power BI.
- Todo commit carrega o ID completo `DEM-013`.

## Success Scenario

Todos os 4 módulos (`P1.1`–`P1.4`) provados em TDD RED → GREEN, `NODE-037..040` concluídos com evidências físicas reexecutáveis e GitHub Actions 2/2 verde nos dois repositórios.

## Consequential Decisions

### D001 — Expansão modular de `src/databricks_factory/powerbi/` para camada semântica P1

Choice: Adicionar `dax_translator.py`, `powerquery_m.py`, `lineage_validator.py` e `homologation_taxonomy.py` em `src/databricks_factory/powerbi/`, reexportando no `__init__.py` e integrando a taxonomia em `scripts/pbi-dax-homologator.py`.

Rationale: Mantém cada responsabilidade semântica isolada, determinística e testável sem depender de Power BI Desktop nem de execução ao vivo no Databricks.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-013-p1-pbi-dax-powerquery-lineage-taxonomy.md`.

Applicability: `src/databricks_factory/powerbi/`, `scripts/pbi-dax-homologator.py`, `tests/test_p1_*.py`.

## Constraints

- Zero aproximações silenciosas em DAX ou Power Query M.
- Zero substituição automática por nome parecido em colunas/medidas ausentes.
- Zero dados pessoais/corporativos; `test_privacy_sanitization.py` verde.

## Delivery Strategy Expectations

- TDD RED → GREEN para cada item (`P1.1`–`P1.4`), evidências físicas `NODE-037..040` e PR #10 validado no CI.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** implementar P1.1–P1.4 em TDD, integrar em `scripts/pbi-dax-homologator.py`, gravar evidências DGE/EDD, abrir PR #10 e mesclar após CI 2/2 verde.
- **Bloqueado:** incluir nomes/dados reais de clientes ou publicar no Power BI.

## Maintainability Expectations

- Paridade exata de `src/databricks_factory/powerbi/`, `scripts/` e `tests/test_p1_*.py` entre `fabrica-dge-if` e `fabrica-edd-converge`.

## Acceptance Criteria

### AC01 — Tradutor DAX multi-tabela e diagnósticos fiéis de relacionamento (P1.1)

Expected: `VAR`/tabelas virtuais resolvidas sem falso positivo, `USERELATIONSHIP`/`TREATAS`/`ISINSCOPE`/`SELECTEDVALUE`/Top N traduzidos em SQL determinístico e M:N / bidirecional ambíguo bloqueados como `pending`.

Sources: `docs/raw_notes/DEM-013-p1-pbi-dax-powerquery-lineage-taxonomy.md`.

Required evidence: L2

Planned verification: `tests/test_p1_1_multitable_dax_translator.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-013/evidence/NODE-037/artifacts/EVD-001-command.json`.

Result: PASS

### AC02 — Power Query M de calendário dinâmico (P1.2)

Expected: `DateTime.LocalNow()` e `Table.AddColumn` avaliados com data dinâmica (sem data fixa) e compilados para Databricks SQL `CURRENT_DATE()`.

Sources: `docs/raw_notes/DEM-013-p1-pbi-dax-powerquery-lineage-taxonomy.md`.

Required evidence: L2

Planned verification: `tests/test_p1_2_powerquery_m_calendar.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-013/evidence/NODE-038/artifacts/EVD-001-command.json`.

Result: PASS

### AC03 — Validador de referências relatório ↔ modelo e linhagem tipada (P1.3)

Expected: Referências ausentes bloqueadas sem chute fuzzy; grafo `visual -> measure -> column -> table -> source` com `confirmed`/`inferred`/`unknown` e bloqueio de homologação para arestas não confirmadas.

Sources: `docs/raw_notes/DEM-013-p1-pbi-dax-powerquery-lineage-taxonomy.md`.

Required evidence: L2

Planned verification: `tests/test_p1_3_reference_validator_and_lineage.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-013/evidence/NODE-039/artifacts/EVD-001-command.json`.

Result: PASS

### AC04 — Taxonomia única de homologação e matriz de cobertura (P1.4)

Expected: Estados mutuamente exclusivos, bloqueio contra promoção indevida a `HOMOLOGATED`, separação de KPIs extras e integração em `scripts/pbi-dax-homologator.py`.

Sources: `docs/raw_notes/DEM-013-p1-pbi-dax-powerquery-lineage-taxonomy.md`.

Required evidence: L2

Planned verification: `tests/test_p1_4_homologation_taxonomy.py`.

Observed evidence: L2

Evidence: `delivery-graph/demands/DEM-013/evidence/NODE-040/artifacts/EVD-001-command.json`.

Result: PASS

## Actual Change Surface

- `src/databricks_factory/powerbi/__init__.py`, `dax_translator.py`, `powerquery_m.py`, `lineage_validator.py`, `homologation_taxonomy.py`
- `scripts/pbi-dax-homologator.py`
- `tests/test_p1_1_multitable_dax_translator.py`, `tests/test_p1_2_powerquery_m_calendar.py`, `tests/test_p1_3_reference_validator_and_lineage.py`, `tests/test_p1_4_homologation_taxonomy.py`

## Delivery Retrospective

### Implementation Summary

Entregues as 4 capacidades P1 do Bloco 2 em TDD (RED → GREEN): tradutor DAX multi-tabela com resolução de `VAR`/tabelas virtuais e diagnósticos fiéis de M:N e bidirecionalidade (`dax_translator.py`), motor Power Query M de calendário dinâmico sem data fixa (`powerquery_m.py`), validador estrito de referências relatório ↔ modelo sem substituição fuzzy + grafo tipado de linhagem (`lineage_validator.py`) e taxonomia única de homologação anti-falso-positivo integrada em `pbi-dax-homologator.py` (`homologation_taxonomy.py`).

### How It Works

`dax_translator.py` resolve `VAR` locais antes do lookup de tabelas físicas, traduz `USERELATIONSHIP`/`TREATAS`/`ISINSCOPE`/`SELECTEDVALUE`/Top N pós-agregação e bloqueia M:N/bidirecional ambíguo sem aproximações; `powerquery_m.py` compila `DateTime.LocalNow()` para `CURRENT_DATE()`; `lineage_validator.py` exige arestas 100% `confirmed` em fontes `databricks_uc` para `can_homologate`; `homologation_taxonomy.py` garante denominador único e bloqueia `HOMOLOGATED` sem referência oficial do Power BI sob contexto equivalente.

### Autonomous Decisions

Fixtures 100% sintéticas e genéricas; zero dados ou nomes reais de relatórios de terceiros; `delivery-graph/view/index.html` sanitizado contra caminhos locais de desenvolvedor.

### Drawbacks and Residual Risks

Bloco 3 (fidelidade interativa HTML/React: slicers simultâneos, datas editáveis, bookmarks como controles de estado, paginação >50k e totais/hierarquia de matriz) segue como próxima entrega planejada.

### Verification Summary

`NODE-037..040` concluídos (`40/40` nós `done`), `IW-012` `VALID` em `completed/`, `validate-dge-evidences.py --demand DEM-013 --rerun`, `validate-factory-flow-gate.py --base main`, `pytest` (279 passed) e `ruff` verdes.

## Knowledge Promotion

- Sempre resolver `VAR` e tabelas virtuais DAX antes da validação de tabelas físicas para eliminar falsos positivos de tabela ausente.
- Nunca substituir colunas/medidas ausentes por nomes parecidos nem promover resultados sem referência do Power BI Desktop sob filtros equivalentes ao estado `HOMOLOGATED`.
