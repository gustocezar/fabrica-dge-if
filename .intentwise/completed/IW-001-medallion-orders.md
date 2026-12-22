---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-001 Orders Medallion Databricks Pipeline
description: Deliver a Serverless Databricks Medallion pipeline for daily orders revenue with PII hashing, idempotent deduplication, and L1-L3 proofs.
tags: [intentwise, delivery, databricks, medallion]
timestamp: 2026-12-22T14:50:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Consolidar eventos brutos de pedidos recebidos em JSON no Unity Catalog Volume em uma tabela Gold governada de receita diária por moeda (`gold_daily_orders_revenue`) sobre Databricks Serverless, com governança de PII, deduplicação idempotente e validação estrita de DABs.

## Outcome

O bundle DABs valida em modo `--strict` contra o workspace `dbx-workshop`, as regras Bronze → Silver → Gold passam em testes determinísticos L2 com hash SHA-256 de PII e quarentena controlada, e a reconciliação financeira Silver (`COMPLETED`) vs Gold fecha com erro zero.

## Target Experience

```text
bronze_orders_raw (Auto Loader JSON)
  -> silver_orders_clean (dedup latest updated_at + SHA-256 PII + expect_or_drop)
  -> gold_daily_orders_revenue (COMPLETED only, Liquid Clustering)
  -> dq_runner.py + DABs strict validate (L1/L2 proof)
```

Operadores executam a validação local e de bundle via Cockpit DGE-IF (`localhost:4175`) ou CLI sem alterar tabelas de produção.

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Lote Bronze com `order_id` duplicado | Silver mantém o registro de maior `updated_at` | Idempotência provada em `tests/test_orders_medallion.py` |
| Pedido com status inválido ou `net_amount < 0` | Linha movida para quarentena com `_quarantine_reason` | Taxa de quarentena auditada em `dq_runner.py` (`<= 5%`) |
| `databricks bundle validate --strict --target dev` | Saída `Validation OK!` sem warnings | `databricks.yml` + `resources/*.yml` conformes ao workspace `dbx-workshop` |

## Experience Rules

- Nenhum registro de `customer_email` em texto claro pode existir em Silver ou Gold.
- Apenas pedidos com status `COMPLETED` compõem `order_count`, `gross_revenue` e `net_revenue` na Gold.
- A reconciliação financeira entre Silver (`COMPLETED`) e Gold deve respeitar tolerância `<= 0.001`.

## Success Scenario

Um lote Bronze com 4 registros (incluindo duplicata de `ORD-1001` e um pedido `CANCELLED`) é processado gerando 3 registros válidos em Silver com `customer_email_hash` SHA-256, 2 linhas agregadas em Gold (`BRL` e `USD`), receita líquida reconciliada em `330.0`, e `databricks bundle validate --strict --target dev` retornando `Validation OK!`.

## Consequential Decisions

### D001 — Serverless-first DABs sem propriedade legada `development` no recurso de pipeline

Choice: Usar `serverless: true` em `resources/orders_medallion.pipeline.yml` e controlar o modo de desenvolvimento exclusivamente via `targets.dev.mode: development` em `databricks.yml`.

Rationale: `databricks bundle validate --strict` rejeita `development: true` no recurso de pipeline como propriedade depreciada.

Evidence basis: repository

Sources: `databricks.yml`, `resources/orders_medallion.pipeline.yml`, saída real de `databricks bundle validate --strict --target dev` no profile `dbx-workshop`.

Applicability: Alinha o template ao contrato atual da CLI Databricks v1.31.0 para todos os ambientes (`dev` e `prod`).

### D002 — Separação entre transformações puras (L2) e orquestração SDP (L3)

Choice: Manter regras de limpeza, deduplicação, hash PII e agregação em `src/databricks_factory/transformations/orders_medallion.py` separadas do wrapper SDP em `src/databricks_factory/pipelines/orders_sdp.py`.

Rationale: Permite executar provas determinísticas L2 localmente em milissegundos via `pytest` e `dq_runner.py` antes de qualquer custo em nuvem.

Evidence basis: repository

Sources: `src/databricks_factory/transformations/orders_medallion.py`, `src/databricks_factory/pipelines/orders_sdp.py`, `tests/test_orders_medallion.py`.

Applicability: Essencial para o motor de evidências do DGE-IF em pipelines Databricks.

## Constraints

- Não executar `databricks bundle deploy` nesta v1.0 piloto (escopo acordado: `validate --strict` + provas locais L1/L2).
- Não versionar credenciais, tokens ou segredos no Git.

## Delivery Strategy Expectations

- Validar primeiro L1 (`databricks.yml` e contratos YAML), depois L2 (`pytest` e `dq_runner.py`), registrando evidências em `delivery-graph/demands/DEM-001/evidence/`.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Maintainability Expectations

- Toda regra de qualidade permanece declarada em `src/databricks_factory/contracts/orders_contract.yaml` e verificada automaticamente por `tests/test_orders_medallion.py` (ver AC02 e AC03).

## Acceptance Criteria

### AC01 — Bundle Databricks válido em modo strict contra `dbx-workshop`

Expected: `databricks bundle validate --strict --target dev` conclui sem erros nem warnings.

Sources: `docs/raw_notes/DEM-001-medallion-orders.md`, `databricks.yml`, `resources/orders_medallion.pipeline.yml`.

Required evidence: L1

Planned verification: Executar `databricks bundle validate --strict --target dev` no diretório raiz e confirmar `Validation OK!` com código de saída 0.

Observed evidence: L1

Result: PASS

Evidence: `databricks bundle validate --strict --target dev` retornou `Validation OK!` no workspace `dbx-workshop` (`gustocezar@gmail.com`) com 0 erros e 0 warnings após remoção da propriedade depreciada `development: true`.

### AC02 — Deduplicação idempotente, quarentena e hash SHA-256 de PII na Silver

Expected: Registros duplicados mantêm o maior `updated_at`, inválidos vão para quarentena e `customer_email` é substituído por `customer_email_hash` SHA-256.

Sources: `docs/raw_notes/DEM-001-medallion-orders.md`, `src/databricks_factory/contracts/orders_contract.yaml`.

Required evidence: L2

Planned verification: Executar `.venv/bin/python -m pytest -v` e confirmar aprovação de todos os testes unitários e de contrato.

Observed evidence: L2

Result: PASS

Evidence: `.venv/bin/python -m pytest -v` executou 4 testes em `tests/test_orders_medallion.py` com 4 passed (0 failed).

### AC03 — Reconciliação financeira Silver→Gold e ausência de PII

Expected: `dq_runner.py` confirma reconciliação Silver (`COMPLETED`) == Gold dentro da tolerância `0.001`, quarentena `<= 5%` e zero vazamento de PII.

Sources: `src/databricks_factory/contracts/orders_contract.yaml`, `src/databricks_factory/quality/dq_runner.py`.

Required evidence: L2

Planned verification: Executar `dq_runner.py --contract src/databricks_factory/contracts/orders_contract.yaml` e verificar `"passed": true` no JSON de saída.

Observed evidence: L2

Result: PASS

Evidence: `dq_runner.py` retornou `"passed": true` com `silver_completed_net: 330.0`, `gold_net: 330.0`, `quarantined_rows: 0` e `no_raw_pii_in_silver_or_gold: true`.

## Agent Autonomy

All implementation decisions not constrained above remain delegated to the implementation agent.

## Anticipated Change Surface

```text
databricks.yml [modify]
resources/orders_medallion.pipeline.yml [modify]
.intentwise/completed/IW-001-medallion-orders.md [create]
.whyloom/decisions/0001-serverless-medallion-pure-transforms.md [create]
delivery-graph/graph.json [modify]
delivery-graph/demands/DEM-001/ [create]
```

## Actual Change Surface

```text
databricks.yml [modified]
resources/orders_medallion.pipeline.yml [modified]
.intentwise/completed/IW-001-medallion-orders.md [created]
.whyloom/decisions/0001-serverless-medallion-pure-transforms.md [created]
delivery-graph/graph.json [modified]
delivery-graph/demands/DEM-001/ [created]
delivery-graph/reports/DEM-001-outcome-brief.md [created]
delivery-graph/reports/review-DEM-001.md [created]
delivery-graph/learnings/dabs-strict-mode-deprecated-development.md [created]
```

## Delivery Retrospective

### Implementation Summary

Conectamos o bundle DABs ao profile `dbx-workshop`, removemos a propriedade depreciada `development: true` detectada pelo modo `--strict`, provamos as transformações Medallion e reconciliação via `pytest` e `dq_runner.py`, e fechamos o ciclo completo DGE-IF (Intentwise, DGE, Whyloom, Brief-Spec e Archflow).

### How It Works

O Cockpit DGE-IF (`apps/cockpit/`) projeta o estado canônico do Git (`graph.json`, `.intentwise/`, `.whyloom/`, `databricks.yml`) e dispara validações allowlisted, enquanto o pipeline SDP (`orders_sdp.py`) e as transformações puras (`orders_medallion.py`) compartilham o mesmo contrato YAML (`orders_contract.yaml`).

### Autonomous Decisions

#### Remoção de `development: true` em `orders_medallion.pipeline.yml`

Decision: Delegar o modo de desenvolvimento exclusivamente ao `targets.dev.mode: development` no `databricks.yml`.

Why: Exigência do validador `--strict` da CLI Databricks v1.31.0.

Alternative considered: Desabilitar `--strict` na validação do bundle.

Rejected because: Enfraqueceria a prova L1 e ocultaria avisos de depreciação reais.

Drawbacks: Nenhum.

### Drawbacks and Residual Risks

- Execução L3 em nuvem (`databricks bundle deploy` / `run`) permanece intencionalmente diferida para a próxima fase conforme escopo aprovado.
- 102 arquivos de KB importados da `copilot-collection` (domínios não-Databricks como Fabric/Power BI) apresentam alerta de >90 dias no hook `kb-staleness-warning` e podem ser revalidados com `/kb-revalidate` ou removidos se não utilizados.

### Verification Summary

- AC01: PASS (L1 — `databricks bundle validate --strict --target dev` OK no workspace `dbx-workshop`)
- AC02: PASS (L2 — `pytest -v` 4/4 passed)
- AC03: PASS (L2 — `dq_runner.py` `"passed": true`, reconciliação `330.0 == 330.0`)

## Knowledge Promotion

- Promovida decisão arquitetural para `.whyloom/decisions/0001-serverless-medallion-pure-transforms.md` (Serverless DABs sem `development: true` em recursos de pipeline + separação entre transformações puras L2 e wrapper SDP L3).
- Registrado aprendizado reutilizável em `delivery-graph/learnings/dabs-strict-mode-deprecated-development.md`.
