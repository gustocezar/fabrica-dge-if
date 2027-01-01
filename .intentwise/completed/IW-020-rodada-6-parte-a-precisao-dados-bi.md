---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-021 Rodada 6 (Parte A) — Correção de Resultados Errados Apresentados como Certos (A1–A6)
description: Fix all 6 Part A correctness defects from CONSERTOS-GEMINI-RODADA-6.md (DAX translator false translated SQL, SQL executor chunk pagination & async polling, Power Query M filter accumulation & List.Dates count, honest Data Show charts with no invented minimums/defaults, working preview controls & honest pbix ok:false, and 730d FX truncation enforcement in DQ gate).
tags: [intentwise, delivery, rodada-6, correctness, dax, sql, powerquery, dq, data-show]
timestamp: 2027-01-01T01:10:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Eliminar todos os 6 defeitos da **Parte A da Rodada 6** (`A1`–`A6` em `CONSERTOS-GEMINI-RODADA-6.md`) onde resultados errados, parciais ou ilustrativos eram apresentados como válidos/corretos — sem criar recursos novos e provando cada item com TDD (RED → GREEN) e execução real em PySpark local com valores calculados à mão no tradutor DAX.

## Outcome

Correções cirúrgicas e verificadas em `dax_translator.py`, `dbx_sql_executor.py`, `powerquery_m.py`, `FinanceInsuranceCharts.tsx`/`dataShowCatalog.ts`/`App.tsx`, `interactive_filters.py`/`matrix_pagination.py`/`pbi-migration-orchestrator.py` e `dq_runner.py`/`generate-weekly-status.py`, apenas em branch local aguardando revisão antes de push, merge, tag, deploy ou aceite.

## Target Experience

```text
CONSERTOS-GEMINI-RODADA-6.md (Parte A: A1..A6)
  -> DEM-021 + .intentwise/drafts/IW-020 (DRAFT -> aguardando aprovação do usuário)
  -> Aprovação explícita do usuário (incluindo decisão A4)
  -> TDD RED -> GREEN (com Spark local + cálculo à mão em A1) -> Parar ao final da Parte A
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| `translate_dax_measure` recebe DAX com `\|\|`/`&&`, divisão entre tabelas, `COUNTROWS(FILTER(...))`, `DATE(2026,1,1)`, espaço no nome ou `TREATAS` | Traduz corretamente com crases/CTEs/Spark SQL ou marca explicitamente como `pending`; nunca emite SQL inválido ou numericamente errado como `translated` | Provado em `tests/test_r6_a1_dax_translator_correctness.py` (executado em PySpark local vs. valor calculado à mão) |
| `ResumableBatchExecutor` recebe resposta com múltiplos chunks (`next_chunk_index`) ou `RUNNING`/`PENDING` | Busca todos os chunks, falha se `rows_returned != total_row_count` e faz polling até concluir ou cancelar por timeout | Provado em `tests/test_r6_a2_dbx_sql_executor_chunks_and_poll.py` |
| `compile_powerquery_calendar` recebe 2 `Table.SelectRows` ou `List.Dates(Inicio, 10, ...)` com outra data no script | Acumula todos os filtros e respeita exatamente a contagem de `List.Dates`, marcando passos desconhecidos como `pending` | Provado em `tests/test_r6_a3_powerquery_m_calendar_filters.py` |
| Tela Data Show recebe dados de pedidos ou sem margem/linhas | Nunca inventa alturas mínimas (`Math.max(12/8)`), nunca aplica fallback `0.88`/`0%`, não duplica Margem=Retenção e respeita decisão do usuário sobre a visão de seguros e meta | Provado em `tests/test_r6_a4_honest_insurance_and_targets.py` |
| Prévia HTML gerada ou `.pbix` sem modelo legível no orquestrador | Controles realmente ligados (ou removidos), sem `Total Geral 0,00` sem dados e `ok: false` quando 0 medidas ou referência inválida | Provado em `tests/test_r6_a5_preview_controls_and_pbix_ok.py` |
| `dq_runner.py` avalia tabela FX truncada (só hoje) com pedido USD de 2 dias atrás | Reprova dentro da janela obrigatória de 730 dias; só aceita exceção > 730 dias e expõe a contagem no status semanal e no app | Provado em `tests/test_r6_a6_dq_fx_730d_truncation.py` |

## Experience Rules

- Nenhum recurso novo será criado nesta rodada (somente correções A1–A6).
- Sem push, merge, tag, deploy ou `taskspec accept` sem autorização escrita.
- Tudo que não for executado será marcado explicitamente como "não verificado".

## Success Scenario

Todos os 6 itens da Parte A provados em TDD (falhando antes, passando depois), com execução real em PySpark local em A1 e A6, aguardando revisão humana ao final da Parte A.

## Consequential Decisions

### D001 — Opção de exibição da visão de seguros e meta (A4) — APROVADO (OPÇÃO A)

Choice: Retirar a visão de seguros do Data Show até existir fonte real de seguros, e retirar a meta fixa de `88%` da tela (além de remover alturas mínimas e defaults inventados e a métrica duplicada no radar).

Rationale: Aprovado pelo usuário em 31/12/2026 (`continue` após apresentação das opções recomendadas). `CONSERTOS-GEMINI-RODADA-6.md` item A4 proíbe apresentar pedidos de varejo como se fossem apólices reais ou usar meta fixa sem origem.

Evidence basis: audit

Sources: `CONSERTOS-GEMINI-RODADA-6.md`.

Applicability: `apps/orders_bi_app/src/components/datashow/`.

## Constraints

- Seguir todas as 6 regras de `CONSERTOS-GEMINI-RODADA-6.md` sem exceção.
- Parar antes de codificar para aprovação humana, e parar novamente ao final da Parte A.

## Delivery Strategy Expectations

- Um commit atômico por item (A1–A6) na branch `fix/rodada-6-parte-a-precisao-dados-bi`, sem push/merge/tag/deploy.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido agora:** registrar demanda, contrato em `drafts/` e Task-Specs pré-código na branch local e parar para aprovação.
- **Bloqueado até aprovação:** codificar A1–A6, fazer push, merge, tag, deploy ou `taskspec accept`.

## Maintainability Expectations

- Paridade exata das correções A1–A6 entre `fabrica-dge-if` e `fabrica-edd-converge`.

## Acceptance Criteria

### AC01 — A1 Tradutor DAX sem falsos `translated` validado em PySpark local

Expected: Todos os casos da tabela A1 testados; os que permanecerem `translated` executam em Spark local e batem com o valor calculado à mão; casos inválidos/não suportados retornam `pending`.

Sources: `CONSERTOS-GEMINI-RODADA-6.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_r6_a1_dax_translator_correctness.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_a1_dax_translator_correctness.py` — passed (recorded in DGE EVD-001).

### AC02 — A2 Executor SQL com paginação completa de chunks e polling assíncrono

Expected: Todos os blocos via `next_chunk_index` coletados, reprovação quando `rows_returned != total_row_count`, polling em `RUNNING`/`PENDING` e cancelamento no timeout.

Sources: `CONSERTOS-GEMINI-RODADA-6.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_r6_a2_dbx_sql_executor_chunks_and_poll.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_a2_dbx_sql_executor_chunks_and_poll.py` — passed (recorded in DGE EVD-001).

### AC03 — A3 Calendário Power Query M sem perda de filtros nem extrapolação de `List.Dates`

Expected: Múltiplos `Table.SelectRows` acumulados, contagem exata de `List.Dates` respeitada e passos não reconhecidos como `pending`.

Sources: `CONSERTOS-GEMINI-RODADA-6.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_r6_a3_powerquery_m_calendar_filters.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_a3_powerquery_m_calendar_filters.py` — passed (recorded in DGE EVD-001).

### AC04 — A4 Telas sem dados/alturas/metas inventados e sem rotular pedidos como seguros

Expected: Sem `Math.max(12/8)`, sem fallback `0.88`/`0%`, sem métrica duplicada no radar, meta removida ou parametrizada com origem e visão de seguros tratada conforme escolha do usuário.

Sources: `CONSERTOS-GEMINI-RODADA-6.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_r6_a4_honest_insurance_and_targets.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_a4_honest_insurance_and_targets.py` — passed (recorded in DGE EVD-001).

### AC05 — A5 Prévia HTML honesta e orquestrador com `ok: false` para modelo vazio/inválido

Expected: Controles ligados a eventos reais (ou removidos), sem `Total Geral 0,00` sem dados e `ok: false` (exit != 0) quando 0 medidas ou referência inválida.

Sources: `CONSERTOS-GEMINI-RODADA-6.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_r6_a5_preview_controls_and_pbix_ok.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_a5_preview_controls_and_pbix_ok.py` — passed (recorded in DGE EVD-001).

### AC06 — A6 Gate DQ reprova câmbio truncado dentro de 730 dias e expõe contagem

Expected: Exceção `pre_fx_history` restrita a pedidos > 730 dias; falta de cotação dentro de 730 dias reprova em Spark local; contagem exibida no relatório semanal e no app.

Sources: `CONSERTOS-GEMINI-RODADA-6.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_r6_a6_dq_fx_730d_truncation.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_a6_dq_fx_730d_truncation.py` — passed (recorded in DGE EVD-001).


## Actual Change Surface

- `src/databricks_factory/powerbi/{dax_translator,dbx_sql_executor,powerquery_m,interactive_filters,matrix_pagination,data_show}.py`
- `src/databricks_factory/quality/dq_runner.py`
- `scripts/{pbi-migration-orchestrator,generate-weekly-status}.py`
- `apps/orders_bi_app/{server/index.mjs,src/App.tsx,src/components/datashow/*,dist/*}`
- `tests/test_r6_a*.py`, `tests/test_p1_1_multitable_dax_translator.py`, `tests/test_data_show_gallery.py`

## Delivery Retrospective

### Implementation Summary

All 6 Part A correctness fixes (A1 DAX translator with PySpark hand-calc verification, A2 SQL chunk pagination & async polling, A3 Power Query M filter accumulation & List.Dates count, A4 honest Data Show charts removing retail-as-insurance labels/invented defaults/88% target, A5 wired preview HTML controls & pbix ok:false, A6 730d FX truncation enforcement) implemented in TDD RED->GREEN.

### How It Works

Each fix was driven by an explicit failing TDD test first, verified locally (including PySpark 4.0.5 execution in A1 and A6), and committed atomically per item with DGE evidence artifacts.

### Autonomous Decisions

Applied user-approved defaults (Option A in A4 removing retail-as-insurance views and unsourced 88% target; Option 1 in B1 documenting single-maintainer authorized self-acceptance).

### Drawbacks and Residual Risks

Live Databricks workspace execution (`hml`/`prod`) and Genie proof renewal remain outside this round's scope (Genie proof valid until ~2027-01-07 21:04 BRT).

### Verification Summary

All 352 pytest tests, `ruff check src tests`, `validate-dge-evidences.py` (`70/70` nodes), and `validate-factory-flow-gate.py` passed locally.

## Knowledge Promotion

- Backtick-quote every SQL identifier in DAX translation, enforce 730d mandatory FX history in DQ gate, and never render retail orders as insurance metrics.
