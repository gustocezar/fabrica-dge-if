---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-003 Rodada 4 Parte A — Integridade de Dados, Câmbio, Paridade e Alertas
description: Close all 7 data integrity, FX freshness, completeness, PII masking, parity counting, and alert email hardening findings (A1–A7) from Rodada 4 audit before code implementation.
tags: [intentwise, delivery, databricks, data-quality, fx, pii, parity, alerts]
timestamp: 2026-12-26T23:55:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Endurecer a integridade de dados, câmbio, paridade de BI e alertas operacionais da fábrica Databricks (**Rodada 4 — Parte A, itens A1–A7**), eliminando 7 lacunas identificadas em auditoria externa: (A1) ausência de validação de valores em BRL e taxas no DQ Gate, (A2) ausência de conferência de completude Bronze → Silver + Quarentena, (A3) uso silencioso de cotação antiga no join da Gold, (A4) falta de encadeamento FX → SDP no orquestrador Medallion, (A5) aceitação de datas parciais/futuras e vazamento de e-mail em campos livres/quarentena, (A6) contagem inflada de comparações puladas e exclusão das 4 medidas BRL na paridade E2E, e (A7) endereço `example.com` como alerta padrão em `hml`/`prod`.

## Outcome

Após aprovação humana deste contrato e execução TDD dos 7 itens, o DQ Gate reprovará qualquer adulteração ou ausência de conversão BRL, perda de pedidos entre Bronze e Silver/Quarentena ou cotação acima de 7 dias; o job `orders_medallion_orchestrator` sincronizará o câmbio antes do pipeline SDP; entradas inválidas ou com formato de e-mail serão rejeitadas/mascaradas igualmente em Spark e Python; a reconciliação E2E contabilizará apenas comparações efetivamente realizadas (incluindo as 4 medidas BRL) reportando puladas à parte; e o deploy em `hml`/`prod` exigirá `alert_email` real via variável/secret rejeitando `example.com`.

## Target Experience

```text
docs/raw_notes/DEM-003-rodada-4-parte-a-integridade-dados.md
  -> .intentwise/drafts/IW-003-rodada-4-parte-a-dados.md (aprovação humana -> ready/)
  -> delivery-graph DEM-003 (REQ-008..REQ-014, NODE-009..NODE-015)
  -> TDD RED -> GREEN em Spark, Python, DABs e Reconciliação BI (A1..A7)
  -> Provas L1/L2 gravadas via npx dge evidence run -> revisão humana
```

Operadores, auditores e pipelines automatizados confiam que nenhum valor em BRL adulterado, pedido perdido, cotação obsoleta, PII disfarçado em campo texto, comparação pulada ou alerta enviado para `example.com` passe despercebido.

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| `gold_orders_daily` com `net_revenue_brl * 10`, taxas nulas ou USD=`0.3` | `dq_runner.py --mode tables` retorna `passed: false` e código de saída `1` | Provado por teste PySpark `tests/test_r4_a1_a4_dq_fx_and_completeness.py` |
| Bronze com 6 pedidos e Silver/Quarentena recebendo apenas 1 | `dq_runner.py --mode tables` reprova check de completude Bronze → Silver+Quarentena | Provado por teste PySpark `tests/test_r4_a1_a4_dq_fx_and_completeness.py` |
| Pedido com cotação mais antiga que `7` dias | `build_gold_orders_daily` gera taxa/BRL `NULL` e `dq_runner` reprova | Provado por teste PySpark `tests/test_r4_a1_a4_dq_fx_and_completeness.py` |
| `updated_at: "12:30"`, `"2026"`, `"9999-12-31T00:00:00Z"`, `order_date: "2099-01-01"`, ou e-mail em `status`/`currency`/`customer_id` | Datas inválidas/futuras vão para quarentena em Spark e Python; e-mails mascarados e nunca ecoados em `_quarantine_reason` | Provado por `tests/test_r4_a5_input_dates_and_pii_masking.py` |
| `bi-e2e-reconciliation.py` em fatia multimoneda | Comparações puladas reportadas em `skipped_comparisons_count`, separadas de `comparisons_count`, com 4 medidas BRL incluídas | Provado por `tests/test_r4_a6_a7_parity_counts_and_alert_email.py` |
| `resolve-target-config.py` / deploy em `hml` ou `prod` com `alert_email` vazio ou `*@example.com` | Validação falha com mensagem explícita exigindo variável/secret de alerta | Provado por `tests/test_r4_a6_a7_parity_counts_and_alert_email.py` |

## Experience Rules

- Nenhum arquivo de código (`src/`, `resources/`, `scripts/`, `databricks.yml`) é alterado antes da aprovação humana deste contrato e dos nós de `DEM-003`.
- Toda correção de A1 a A7 começa com teste falhando (RED) reproduzindo exatamente o defeito descrito na auditoria.
- `docs/GENIE-PARITY-PROOF.json` permanece intocado (data e valores preservados).
- Nenhum e-mail pessoal ou credencial/ID de workspace real pode ser gravado em arquivo rastreado pelo Git.

## Success Scenario

Todos os 7 itens da Parte A (`A1`–`A7`) possuem testes automatizados que falham antes da correção e passam depois, os gates L1/L2 existentes continuam passando sem enfraquecimento, e todas as evidências físicas de `NODE-009`..`NODE-015` são gravadas via `npx dge evidence run` na branch `fix/rodada-4-parte-a` antes da revisão humana.

## Consequential Decisions

### D001 — Configuração de `alert_email` via variável/secret obrigatória de deploy (A7)

Choice: Exigir `alert_email` via variável/secret no deploy (`BUNDLE_VAR_alert_email` / `--var alert_email=...`), sem fallback `example.com` aceito em `hml`/`prod` e sem gravar e-mail pessoal no Git.

Rationale: Aprovado explicitamente pelo usuário; elimina envio silencioso de alertas para `example.com` preservando a política de privacidade do repositório (`tests/test_privacy_sanitization.py`).

Evidence basis: user-decision

Sources: `docs/raw_notes/DEM-003-rodada-4-parte-a-integridade-dados.md`, `databricks.yml`.

Applicability: Aplicável a todos os jobs Databricks nos targets `dev`, `hml` e `prod`.

### D002 — Limite de idade de cotação FX de 7 dias aplicado na Gold e no DQ Gate (A1/A3)

Choice: Aplicar `max_fx_age_days = 7` diretamente no join *as-of* de `build_gold_orders_daily` e validar `*_brl`, `fx_rate_to_brl`, `fx_rate_date` e ausência de taxas nulas no `dq_runner.py --mode tables`.

Rationale: Impede que falhas ou pausas no job de câmbio façam pedidos recentes serem convertidos silenciosamente por cotações antigas.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-003-rodada-4-parte-a-integridade-dados.md`, `src/databricks_factory/pipelines/orders_sdp.py`, `src/databricks_factory/quality/dq_runner.py`.

Applicability: Aplicável a toda tabela Gold com conversão cambial histórica.

### D003 — Contagem separada de comparações puladas e inclusão das 4 medidas BRL na paridade (A6)

Choice: Separar `comparisons_count` (efetivamente comparadas) de `skipped_comparisons_count` (puladas por bloqueio multimoneda) em `bi-e2e-reconciliation.py` e incluir as 4 medidas BRL (`Gross Revenue (BRL)`, `Net Revenue (BRL)`, `Discount Amount (BRL)`, `Average Ticket (BRL)`) na reconciliação 4-way.

Rationale: Elimina contagem inflada (115 vs 99 reais) e fecha a lacuna de paridade das medidas consolidadas em BRL.

Evidence basis: repository

Sources: `scripts/bi-e2e-reconciliation.py`, `docs/raw_notes/DEM-003-rodada-4-parte-a-integridade-dados.md`.

Applicability: Aplicável aos relatórios de paridade, Portal e apresentações executivas.

## Constraints

- Branch dedicada `fix/rodada-4-parte-a`; proibido `push`, `merge`, `tag`, `deploy` e acesso ao workspace Databricks sem autorização explícita.
- Não alterar `docs/GENIE-PARITY-PROOF.json`.
- Parar ao final da Parte A (`A1`–`A7`) para revisão antes de iniciar a Parte B.

## Delivery Strategy Expectations

- Executar provas L1 (`ruff`, `resolve-target-config.py`, `validate-factory-spec.py`) e L2 (PySpark local `orders_sdp.py` + `dq_runner.py`, `bi-e2e-reconciliation.py`, suíte completa `pytest`), gravando evidências reais de cada nó em `delivery-graph/demands/DEM-003/evidence/`.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido nesta fase (pré-aprovação):** registrar nota bruta, contrato em `drafts/`, demanda `DEM-003`, requisitos `REQ-008..REQ-014` e nós `NODE-009..NODE-013` em `delivery-graph/`.
- **Bloqueado até aprovação humana (Gate 1 / Gate 2):** alterar código em `src/`, `resources/`, `scripts/` ou `databricks.yml`, executar `git push`, `merge`, `tag`, `deploy` ou acessar o workspace Databricks.
- **Proibido na rodada:** editar `docs/GENIE-PARITY-PROOF.json` ou gravar e-mail pessoal/credenciais no Git.

## Maintainability Expectations

- Qualquer nova regra de validação de data, PII ou FX adicionada na Silver/Gold deve manter equivalência entre `orders_sdp.py` (Spark), `orders_medallion.py` (Python) e `dq_runner.py` (Gate).

## Acceptance Criteria

### AC01 — DQ Gate valida valores em BRL e taxas contra `bcb_ptax_daily_rates` (A1)

Expected: `dq_runner.py --mode tables` reprova `net_revenue_brl * 10`, taxas/BRL nulas, taxa USD alterada para `0.3` e pedido USD sem cotação.

Sources: `docs/raw_notes/DEM-003-rodada-4-parte-a-integridade-dados.md`, `src/databricks_factory/quality/dq_runner.py`.

Required evidence: L2

Planned verification: Teste PySpark dedicado com as 4 sabotagens reprovando no `dq_runner.py`.

Observed evidence: L2

Result: PASS

Evidence: tests/test_r4_a1_a2_dq_brl_and_completeness.py (EVD-001 em NODE-009): 4 sabotagens BRL/FX reprovam em PySpark.

### AC02 — DQ Gate verifica completude Bronze → Silver + Quarentena (A2)

Expected: Todo `order_id` distinto da Bronze existe na Silver ou na Quarentena; registros sem `order_id` são tratados separadamente na Quarentena; perda de 5 de 6 pedidos reprova o gate.

Sources: `docs/raw_notes/DEM-003-rodada-4-parte-a-integridade-dados.md`, `src/databricks_factory/quality/dq_runner.py`.

Required evidence: L2

Planned verification: Teste PySpark com 5 de 6 pedidos ausentes reprovando no `dq_runner.py`.

Observed evidence: L2

Result: PASS

Evidence: tests/test_r4_a1_a2_dq_brl_and_completeness.py (EVD-001 em NODE-009): 5 de 6 pedidos ausentes e order_id nulo validados.

### AC03 — Limite de idade de cotação FX no join da Gold (A3)

Expected: `build_gold_orders_daily` aplica idade máxima de 7 dias no join *as-of*; cotação de 332 dias atrás gera valor BRL `NULL` e faz o DQ Gate reprovar.

Sources: `docs/raw_notes/DEM-003-rodada-4-parte-a-integridade-dados.md`, `src/databricks_factory/pipelines/orders_sdp.py`.

Required evidence: L2

Planned verification: Teste PySpark com pedido em 30/11 e cotação em 02/01 reprovando conversão e gate.

Observed evidence: L2

Result: PASS

Evidence: tests/test_r4_a3_a4_fx_age_and_orchestrator.py (EVD-001 em NODE-010): cotação de 332 dias gera BRL nulo e falha DQ Gate.

### AC04 — Câmbio encadeado antes do pipeline no `orders_medallion_orchestrator` (A4)

Expected: `resources/orders_quality_job.job.yml` executa a sincronização FX (`bcb_ptax_sync.py`) antes da task do pipeline SDP (com `depends_on`).

Sources: `docs/raw_notes/DEM-003-rodada-4-parte-a-integridade-dados.md`, `resources/orders_quality_job.job.yml`.

Required evidence: L1

Planned verification: Teste estrutural do YAML do job verificando ordem e `depends_on` entre FX, SDP e DQ Gate.

Observed evidence: L1

Result: PASS

Evidence: tests/test_r4_a3_a4_fx_age_and_orchestrator.py (EVD-001 em NODE-010): ensure_fx_reference_tables encadeada antes de run_orders_sdp.

### AC05 — Datas ISO estritas, bloqueio de futuro e mascaramento de e-mail em campos livres (A5)

Expected: Spark e Python rejeitam `updated_at: "12:30"`, `"2026"`, `"9999-12-31T00:00:00Z"` e `order_date: "2099-01-01"`; `_quarantine_reason` nunca copia valor bruto recebido; textos com formato de e-mail em `status`, `currency` e `customer_id` são mascarados em Silver e Quarentena.

Sources: `docs/raw_notes/DEM-003-rodada-4-parte-a-integridade-dados.md`, `src/databricks_factory/pipelines/orders_sdp.py`, `src/databricks_factory/transformations/orders_medallion.py`.

Required evidence: L2

Planned verification: Teste PySpark + Python cobrindo todas as 6 entradas da tabela A5.

Observed evidence: L2

Result: PASS

Evidence: tests/test_r4_a5_input_dates_and_pii_masking.py (EVD-001 em NODE-011): datas ISO/futuro rejeitadas e e-mails mascarados em Spark e Python.

### AC06 — Paridade E2E conta só comparações efetivas e inclui as 4 medidas BRL (A6)

Expected: `scripts/bi-e2e-reconciliation.py` não soma itens pulados em `comparisons_count`, reporta `skipped_comparisons_count` separadamente, inclui as 4 medidas BRL e textos/telas/slides refletem os números reais.

Sources: `docs/raw_notes/DEM-003-rodada-4-parte-a-integridade-dados.md`, `scripts/bi-e2e-reconciliation.py`.

Required evidence: L2

Planned verification: Teste unitário e execução de `bi-e2e-reconciliation.py` validando contagens separadas e presença das 4 medidas BRL.

Observed evidence: L2

Result: PASS

Evidence: tests/test_r4_a6_parity_counts_and_brl.py (EVD-001 em NODE-012): 127 executadas (99 nativas + 28 BRL) e 16 puladas B3 em separado.

### AC07 — `alert_email` obrigatório no deploy sem `example.com` em `hml`/`prod` (A7)

Expected: `databricks.yml` e `scripts/resolve-target-config.py` exigem `alert_email` real via variável/secret no deploy e reprovam `example.com` ou vazio em `hml` e `prod`, sem commitar e-mail pessoal no Git.

Sources: `docs/raw_notes/DEM-003-rodada-4-parte-a-integridade-dados.md`, `databricks.yml`, `scripts/resolve-target-config.py`.

Required evidence: L1

Planned verification: Teste em `tests/test_r4_a6_a7_parity_counts_and_alert_email.py` reprovando `example.com` e vazio em `hml`/`prod` e aceitando override via variável/secret.

Observed evidence: L1

Result: PASS

Evidence: tests/test_r4_a7_alert_email_enforcement.py (EVD-001 em NODE-013): alert_email obrigatório no deploy, example.com bloqueado em hml/prod.

## Actual Change Surface

- `src/databricks_factory/quality/dq_runner.py` (A1 BRL/FX + A2 completude Bronze → Silver/Quarentena)
- `src/databricks_factory/pipelines/orders_sdp.py` (A3 idade máxima FX 7d + A5 datas ISO/futuro e mascaramento de e-mail)
- `src/databricks_factory/transformations/orders_medallion.py` (A5 equivalência Python)
- `resources/orders_quality_job.job.yml` (A4 encadeamento FX → SDP)
- `scripts/bi-e2e-reconciliation.py`, `apps/factory_portal/public/index.html`, `README.md`, `docs/DATA-GOVERNANCE-CATALOG.md`, `docs/architecture/*.html` (A6 contagem honesta 127 executadas + 16 puladas B3 + 4 medidas BRL)
- `databricks.yml`, `scripts/resolve-target-config.py`, `.github/workflows/ci-dge-if.yml` (A7 `alert_email` obrigatório no deploy sem `example.com` em `hml`/`prod`)
- `tests/test_r4_a1_a2_dq_brl_and_completeness.py`, `tests/test_r4_a3_a4_fx_age_and_orchestrator.py`, `tests/test_r4_a5_input_dates_and_pii_masking.py`, `tests/test_r4_a6_parity_counts_and_brl.py`, `tests/test_r4_a7_alert_email_enforcement.py`

## Delivery Retrospective

### Implementation Summary

Todos os 7 itens da Parte A (`A1`–`A7`) foram registrados antes do código (`DEM-003` + `IW-003`), aprovados pelo usuário, implementados com TDD (RED → GREEN) na branch `fix/rodada-4-parte-a` e provados por evidências físicas `EVD-001` em `NODE-009..NODE-013`.

### How It Works

`dq_runner.py` valida BRL (`*_brl = native * fx_rate_to_brl`), taxa/data contra `bcb_ptax_daily_rates` e completude Bronze → Silver/Quarentena; `orders_sdp.py` aplica janela máxima de 7 dias no join *as-of* da Gold e bloqueia datas parciais/futuras e e-mails em campos livres (espelhado em `orders_medallion.py`); `orders_quality_job.job.yml` encadeia FX antes de SDP; `bi-e2e-reconciliation.py` separa `127` comparações executadas (`99` nativas + `28` BRL) de `16` puladas B3; `resolve-target-config.py` e `databricks.yml` exigem `alert_email` real em `hml`/`prod`.

### Autonomous Decisions

- Fixtures legadas de teste do DQ Gate (`test_item5`, `test_r2_a4`, `test_r3_a7`) foram atualizadas para manter consistência real Bronze → Silver/Quarentena e tabela FX sem enfraquecer nenhuma asserção.
- Caminhos absolutos emitidos por `npx dge` em `delivery-graph/` foram sanitizados para preservar o gate de privacidade.

### Drawbacks and Residual Risks

- Execução ao vivo no workspace Databricks (`dev`, `hml`, `prod`) e CI remoto no GitHub Actions não foram executados nesta rodada (Regra 1: aguardando revisão e autorização explícita).
- A prova da Genie (`docs/GENIE-PARITY-PROOF.json`) permanece intocada (Regra 5) e vence em `2027-01-02T13:11:24Z`.

### Verification Summary

- `NODE-009..NODE-013`: 5/5 verificados e encerrados via `npx --no-install dge evidence run`, `dge verify` e `dge done` (`13/13 done` no grafo).
- Suíte local completa (`pytest -q`, `ruff`, `validate-factory-spec.py`, `ontology-engine.py validate`, `dge validate`, `test_privacy_sanitization.py`) executada e verde.

## Knowledge Promotion

- `F.col(...).rlike()` e `F.regexp_replace()` no PySpark recebem regex Java crua (`\.`), diferente de `F.expr("... RLIKE '...'")` que exige escape SQL (`\\\\.`).
- Fixtures de teste do DQ Gate precisam manter completude real Bronze → Silver/Quarentena e tabela `bcb_ptax_daily_rates` para não mascarar regressões de A1/A2.
- `npx --no-install dge` grava o caminho local absoluto em `delivery-graph/view/index.html`; sempre sanitizar antes de commitar (validado por `tests/test_privacy_sanitization.py`).
