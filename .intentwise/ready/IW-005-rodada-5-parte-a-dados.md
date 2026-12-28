---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-006 Rodada 5 Parte A — Integridade Bronze-Silver, Resiliência FX, Histórico >730d, PII order_id/status, Paridade Independente, alert_email e v5.3.1
description: Close Rodada 5 Parte A (A1–A7) data integrity, FX resilience, PII sanitization, independent parity count test, alert_email enforcement, and v5.3.1 preparation without moving v5.3.0.
tags: [intentwise, delivery, data-quality, fx, pii, parity, dabs, rodada-5]
timestamp: 2026-12-28T01:55:00Z
---

# Intentwise Delivery Contract

Status: APPROVED

## Intent

Corrigir os 7 achados de dados e release da **Rodada 5 — Parte A (`A1`–`A7`)**: (A1) preparar `v5.3.1` com o hotfix FX já na `main` sem mover `v5.3.0` (registrando o problema conhecido da `v5.3.0`), (A2) conferir valores e versão válida mais recente entre Bronze e Silver no `dq_runner.py`, (A3) permitir fallback degradado com aviso quando a API FX falhar mas já houver cotações USD/MXN ≤ 7 dias no orquestrador (mantendo falha no job diário de câmbio), (A4) evitar que pedidos em moeda estrangeira anteriores aos 730 dias travem o gate permanentemente (conforme política escolhida pelo usuário), (A5) tornar o teste de contagem de paridade independente contra regressão de soma de puladas e explicitar o caráter de taxas demo nas 28 comparações BRL locais, (A6) quarentenar/mascarar e-mail em `order_id` e não gravar valores fora da allowlist em `status` na quarentena, e (A7) exigir `alert_email` sem default vazio no `databricks.yml` recusando `example.com`/`example.org`/`example.net`.

## Outcome

O gate de qualidade detecta atualizações perdidas e adulterações entre Bronze e Silver, o pipeline de pedidos continua resiliente a quedas pontuais da API FX quando existe cotação recente, nenhum e-mail em `order_id` nem telefone em `status` vaza em texto claro, o teste de paridade impede contagem inflada de voltar, o bundle exige `alert_email` real e a `v5.3.1` fica preparada com documentação honesta.

## Target Experience

```text
docs/raw_notes/DEM-006-rodada-5-parte-a-dados-v531.md
  -> .intentwise/drafts/IW-005-rodada-5-parte-a-dados.md (aguardando aprovação)
  -> delivery-graph DEM-006 (REQ-021..027, NODE-019..024)
  -> TDD RED -> GREEN em dq_runner.py, bcb_ptax_sync.py, orders_sdp.py, orders_medallion.py, databricks.yml e testes
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Cancelamento recente na Bronze não aplicado na Silver ou valor 10x na Silver (A2) | `dq_runner.py --mode tables` reprova com código `1` | Provado em `tests/test_r5_a2_bronze_silver_value_and_cdc_integrity.py` |
| API FX fora do ar no orquestrador com taxa USD/MXN ≤ 7d já gravada (A3) | `bcb_ptax_sync.py --allow-cached-fallback` retorna `0` com aviso explícito; sem taxa recente retorna `1` | Provado em `tests/test_r5_a3_a4_fx_resilience_and_old_orders.py` |
| Pedido em USD anterior aos 730 dias (A4) | Tratado pela política aprovada (expansão dinâmica do histórico ou contagem separada de pré-corte, nunca ignorado em silêncio) | Provado em `tests/test_r5_a3_a4_fx_resilience_and_old_orders.py` |
| Regressão somando comparações puladas ao total em `bi-e2e-reconciliation.py` (A5) | Teste independente reprova imediatamente | Provado em `tests/test_r5_a5_parity_independent_count.py` |
| `order_id: "joao@x.com"` ou telefone em `status` (A6) | Vai para quarentena com `order_id` mascarado e `status` sanitizado (nunca texto livre fora da allowlist) | Provado em `tests/test_r5_a6_order_id_email_and_status_sanitization.py` |
| `databricks.yml` sem `alert_email` ou com `example.org`/`example.net` (A7) | Variável obrigatória no bundle + `resolve-target-config.py` reprova | Provado em `tests/test_r5_a7_alert_email_required_and_domains.py` |

## Experience Rules

- Nunca mover a tag `v5.3.0` nem editar `docs/GENIE-PARITY-PROOF.json`.
- Todo commit em caminhos protegidos carrega o ID completo `DEM-006` (nunca apelidos).
- Não iniciar código antes da aprovação explícita do usuário.

## Success Scenario

Todos os 7 itens (`A1`–`A7`) possuem testes RED → GREEN provados localmente, evidências reais gravadas via `dge evidence run` em `NODE-019..024` e verificadas por `validate-dge-evidences.py --rerun`, e zero regressões na suíte completa.

## Consequential Decisions

### D001 — Política para pedidos em moeda estrangeira anteriores aos 730 dias (A4)

Choice: Aprovado pelo usuário (Opção 1): expandir dinamicamente o início do histórico FX pela menor `order_date` em moeda estrangeira presente nos dados (buscando janelas históricas compatíveis na BCB PTAX / Frankfurter), com fallback explícito em contagem separada (`pre_fx_history_orders_count`) caso a API não possua cotação para datas ainda anteriores — nunca ignorando em silêncio nem travando execuções futuras permanentemente.

Rationale: Evita que um único registro histórico bloqueie todas as execuções diárias indefinidamente, preservando transparência contábil.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-006-rodada-5-parte-a-dados-v531.md`.

Applicability: `orders_sdp.py`, `bcb_ptax_sync.py` e `dq_runner.py`.

### D002 — Preservar `v5.3.0` imutável e preparar `v5.3.1` (A1)

Choice: Manter `v5.3.0` no commit original (`5815ed8` / `baabf99`), documentar explicitamente o defeito conhecido da carga FX 730d na `v5.3.0` e subir `spec_version` para `"5.3.1"` (criando a tag somente após CI verde e autorização explícita).

Rationale: Garante rastreabilidade e imutabilidade de releases publicadas.

Evidence basis: repository

Sources: `docs/RELEASE-v5.0-AUDIT.md`, `docs/spec/factory-blueprint.yaml`.

Applicability: Releases e documentação de auditoria dos dois repositórios.

## Constraints

- Branch local `fix/rodada-5-parte-a`; sem `push`, `merge`, `tag`, `deploy` e sem consultar o Databricks.
- `docs/GENIE-PARITY-PROOF.json` intacto (`diff = 0`).

## Delivery Strategy Expectations

- Parar após registro pré-código para aprovação do usuário (Regra 2).
- Executar somente Parte A (`A1`–`A7`) em TDD estrito (RED → GREEN) após aprovação, e parar novamente antes da Parte B.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: DEFERRED

## Agent Autonomy

- **Permitido nesta etapa:** criar nota bruta, contrato `DRAFT` e grafo `DEM-006` (`NODE-019..024`), e parar para aprovação.
- **Bloqueado até aprovação:** editar qualquer arquivo de código/teste, `push`, `merge`, `tag`, `deploy`, Databricks e edição de `docs/GENIE-PARITY-PROOF.json`.

## Maintainability Expectations

- Toda regra nova em Spark e Python mantém paridade entre `orders_sdp.py` e `orders_medallion.py` e é coberta por teste de mutação/regressão dedicado.

## Acceptance Criteria

### AC01 — Preparação `v5.3.1` e registro de problema conhecido da `v5.3.0` (A1)

Expected: `spec_version: "5.3.1"`, tag `v5.3.0` intacta e aviso explícito do problema conhecido de `v5.3.0` na documentação de auditoria.

Sources: `docs/raw_notes/DEM-006-rodada-5-parte-a-dados-v531.md`.

Required evidence: L1

Planned verification: `tests/test_r5_a1_v531_and_v530_known_issue.py`.

Observed evidence: NONE

Result: UNPROVEN

### AC02 — Conciliação Bronze ↔ Silver por versão válida mais recente e valores (A2)

Expected: `dq_runner.py` reprova cancelamento recente não aplicado e valores 10x na Silver, aprovando base limpa e caso de versão recente quarentenada.

Sources: `docs/raw_notes/DEM-006-rodada-5-parte-a-dados-v531.md`.

Required evidence: L2

Planned verification: `tests/test_r5_a2_bronze_silver_value_and_cdc_integrity.py`.

Observed evidence: NONE

Result: UNPROVEN

### AC03 — Resiliência FX no orquestrador e tratamento de pedidos >730d (A3–A4)

Expected: Orquestrador prossegue com aviso explícito quando API FX falha e tabela tem USD/MXN ≤ 7d (falhando sem taxa recente; job diário continua falhando); pedidos anteriores a 730d tratados conforme decisão aprovada sem omissão silenciosa.

Sources: `docs/raw_notes/DEM-006-rodada-5-parte-a-dados-v531.md`.

Required evidence: L2

Planned verification: `tests/test_r5_a3_a4_fx_resilience_and_old_orders.py`.

Observed evidence: NONE

Result: UNPROVEN

### AC04 — Contagem independente de paridade e transparência das taxas demo BRL (A5)

Expected: Teste conta comparações de forma independente e reprova se puladas voltarem a ser somadas; textos distinguem 28 comparações BRL em Python (taxas demo) de execução ao vivo no Databricks.

Sources: `docs/raw_notes/DEM-006-rodada-5-parte-a-dados-v531.md`.

Required evidence: L2

Planned verification: `tests/test_r5_a5_parity_independent_count.py`.

Observed evidence: NONE

Result: UNPROVEN

### AC05 — Quarentena/máscara de e-mail em `order_id` e sanitização de `status` (A6)

Expected: `order_id` com e-mail vai para quarentena mascarado (consistente na conferência Bronze ↔ Silver/Quarentena) e telefone/valor fora da allowlist em `status` não é gravado em texto claro na quarentena.

Sources: `docs/raw_notes/DEM-006-rodada-5-parte-a-dados-v531.md`.

Required evidence: L2

Planned verification: `tests/test_r5_a6_order_id_email_and_status_sanitization.py`.

Observed evidence: NONE

Result: UNPROVEN

### AC06 — `alert_email` obrigatório no bundle principal e bloqueio de domínios de exemplo (A7)

Expected: `databricks.yml` não tem `default: ""` em `alert_email` e `resolve-target-config.py` bloqueia `example.com`, `example.org` e `example.net`.

Sources: `docs/raw_notes/DEM-006-rodada-5-parte-a-dados-v531.md`.

Required evidence: L1

Planned verification: `tests/test_r5_a7_alert_email_required_and_domains.py`.

Observed evidence: NONE

Result: UNPROVEN
