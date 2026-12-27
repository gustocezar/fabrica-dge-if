# Status Semanal Técnico — Fabrica Agentica DGE-IF — Databricks (2026-W52)

**Gerado em:** 2026-12-27 14:44 UTC · **Fonte:** Grafo DGE (`delivery-graph/graph.json`) · **Janela:** últimos 7 dias · **Progresso:** 13/18 nós (72%)

<!-- briefspec:checkpoint:v1 -->
## Resumo Executivo Orient (30 segundos)
- **Onde estamos:** 13/18 entregas concluídas (`done`), 5 em andamento/prontas, 0 bloqueadas, 0 lacunas abertas.
- **Qualidade & FinOps:** Data Quality = `PASS` · FinOps Guardrails = `PASS` · Azure Boards Parent PBI = `não vinculado`.
- **Governança do Fluxo:** 19 commit(s) sem demanda/tarefa na janela · **Próximo marco:** Concluir e provar 5 entrega(s) em andamento (NODE-014, NODE-015, NODE-016).
- **Memória & Aprendizados:** 1 decisão(ões) Whyloom · 1 aprendizado(s) `/dge-compound` · 20 commit(s) na janela.
<!-- /briefspec -->

## 1. Atividades (Grafo DGE (`delivery-graph/graph.json`))

| ID | Título | Status | Card Azure DevOps / Aceite |
| :--- | :--- | :---: | :--- |
| `NODE-001` | Validar Contrato Intentwise e Bundle DABs (L1) | `done` | `dry-run:NODE-001` |
| `NODE-002` | Provar Transformacoes Medallion Bronze->Silver->Gold (L2) | `done` | `dry-run:NODE-002` |
| `NODE-003` | Executar Data Quality Gate & Reconciliacao Financeira (L2) | `done` | `dry-run:NODE-003` |
| `NODE-004` | Consolidar Whyloom, Auditoria e Outcome Brief (L2) | `done` | `dry-run:NODE-004` |
| `NODE-005` | Criar UC Metric View YAML 1.1 e DABs SQL Job (L1) | `done` | `—` |
| `NODE-006` | Provar paridade numerica DAX vs UC Metric View (L2) | `done` | `—` |
| `NODE-007` | Construir Databricks App React migrado do Power BI (L2) | `done` | `—` |
| `NODE-008` | Fechar IW-002, Outcome Brief e Status Semanal (DEM-002) | `done` | `—` |
| `NODE-009` | A1-A2: Validar BRL/taxas e completude Bronze->Silver+Quarentena no DQ Gate | `done` | `—` |
| `NODE-010` | A3-A4: Limite de idade FX no join da Gold e encadeamento FX->SDP no orquestrador | `done` | `—` |
| `NODE-011` | A5: Endurecer datas ISO/futuro, _quarantine_reason e mascaramento de e-mail (Spark+Python) | `done` | `—` |
| `NODE-012` | A6: Contagem honesta de paridade (puladas separadas) + 4 medidas BRL + docs/UI/slides | `done` | `—` |
| `NODE-013` | A7: Exigir alert_email real no deploy e bloquear example.com em hml/prod | `done` | `—` |
| `NODE-014` | B1-B2: Registro retroativo R1-R3 e gate de fluxo obrigatorio no CI | `ready` | `—` |
| `NODE-015` | B3: Auditor de evidencias DGE (bloqueio echo ok + reexecucao CI) | `ready` | `—` |
| `NODE-016` | B4: Status semanal real (tasks/_state.yaml EDD, marco dinamico, commits sem demanda) | `ready` | `—` |
| `NODE-017` | B5: Portal cloud-safe (FACTORY_STATE_DIR, npx --no-install, capabilities, propose-pr real) | `ready` | `—` |
| `NODE-018` | B6: Alinhar v5.3.0, sincronizar /apresentacoes e transparencia EDD | `ready` | `—` |

## 2. Qualidade de Dados (L2) & FinOps
- **Data Quality (`orders_contract.yaml`):** `PASS` — métricas: `{"bronze_input_rows": 4, "silver_valid_rows": 3, "quarantined_rows": 0, "gold_rows": 1, "silver_completed_net": 330.0, "gold_net": 330.0}`
- **FinOps (`finops_budget.yaml`):** `PASS` — centro de custo: `CC-DATA-ANALYTICS`, orçamentos: `{"max_daily_dbu_dev": 25, "max_monthly_usd_dev": 300, "max_monthly_usd_prod": 2500, "max_estimated_usd_per_demand": 15.0}`

## 3. Contratos, Decisões & Aprendizados
- **Contratos Intentwise concluídos:** `IW-001-medallion-orders.md`, `IW-002-pbi-to-databricks-app.md`, `IW-003-rodada-4-parte-a-dados.md`
- **Decisões Whyloom (`DEC-*`):** `0001-serverless-medallion-pure-transforms.md`
- **Aprendizados DGE (`learnings/`):** `dabs-strict-mode-deprecated-development.md`

## 4. Histórico de Commits da Semana

- `9c49846` (2026-12-27) — feat(r4-b3): add DGE evidence command integrity auditor blocking echo ok and supporting CI --rerun
- `d0c3788` (2026-12-27) — feat(r4-b1-b2): enforce CI factory flow gate (demand/Task-Spec or FLOW-WAIVER) and validate all EDD Task-Specs
- `439b7e1` (2026-12-27) — chore(DEM-005): register B1 retroactive DEM-004 and pre-code DEM-005/IW-004 (REQ-015..020, NODE-014..018)
- `257fb57` (2026-12-27) — fix(r4-a5-a6): preserve full precision on consolidatedBrl.averageTicket (0.00% diff) and align A3 currency test with A5 clean quarantine reason
- `de5606f` (2026-12-27) — chore(DEM-003): record physical EVD-001 for NODE-009..013 and verify IW-003 in completed/
- `dbf98d7` (2026-12-27) — fix(r4-a7): require real alert_email via deploy variable/secret and block example.com in hml/prod
- `4e5e80c` (2026-12-27) — docs(r4-a6): sync README, governance catalog, and slides with 127 executed + 16 skipped parity counts
- `e68e5fa` (2026-12-27) — chore(privacy): sanitize local path emitted by dge viewer in delivery-graph/view/index.html
- `175d7cb` (2026-12-27) — fix(r4-a6): exclude skipped B3 checks from parity count, report skipped separately, and verify all 4 BRL measures
- `0defd0c` (2026-12-27) — fix(r4-a5): enforce strict ISO updated_at, future date bounds, clean quarantine reasons, and email masking in Spark & Python

## 5. Pendências de Governança — Commits sem demanda/tarefa

- ⚠️ `257fb57` (2026-12-27) — fix(r4-a5-a6): preserve full precision on consolidatedBrl.averageTicket (0.00% diff) and align A3 currency test with A5 clean quarantine reason (`apps/factory_portal/server/index.mjs, apps/orders_bi_app/server/index.mjs`)
- ⚠️ `175d7cb` (2026-12-27) — fix(r4-a6): exclude skipped B3 checks from parity count, report skipped separately, and verify all 4 BRL measures (`apps/factory_portal/public/index.html`)
- ⚠️ `0defd0c` (2026-12-27) — fix(r4-a5): enforce strict ISO updated_at, future date bounds, clean quarantine reasons, and email masking in Spark & Python (`src/databricks_factory/pipelines/orders_sdp.py, src/databricks_factory/transformations/orders_medallion.py`)
- ⚠️ `2f073db` (2026-12-27) — fix(r4-a3-a4): enforce 7-day max FX age in build_gold_orders_daily and chain FX sync before SDP in orchestrator (`resources/orders_quality_job.job.yml, src/databricks_factory/pipelines/orders_sdp.py`)
- ⚠️ `f21053a` (2026-12-27) — fix(r4-a1-a2): validate BRL values/FX rates against bcb_ptax_daily_rates and Bronze->Silver/Quarantine completeness in DQ gate (`src/databricks_factory/quality/dq_runner.py`)
- ⚠️ `213e487` (2026-12-26) — docs(v5.2.0): align README, playbook, decks, blueprint & portal labels + add version consistency test (`apps/factory_portal/public/index.html, apps/factory_portal/server/index.mjs`)
- ⚠️ `3583863` (2026-12-26) — fix(fx-history): default lookback_days to 730 (2 years) so 2025 historical orders resolve exact BCB PTAX/Frankfurter rates (`src/databricks_factory/metrics/bcb_ptax_sync.py`)
- ⚠️ `08ec792` (2026-12-26) — chore(r3-part-b): include ONTOLOGY-AND-GENIE-READINESS.md in Genie test clones and refresh tracked orders_bi_app/dist (`apps/orders_bi_app/dist/assets/index-JhXvIdGG.js, apps/orders_bi_app/dist/index.html`)
- ⚠️ `f63f512` (2026-12-26) — fix(r3-b11): update stale 103->115 comparison counts and confirmed FX source policy (`src/databricks_factory/metrics/fx_normalization.py`)
- ⚠️ `a7273c5` (2026-12-26) — fix(r3-b8): filter usage_unit='DBU', evaluate 24h and 30d NO_DATA separately, label CI simulated billing check as policy rule test (`src/databricks_factory/finops/billing_usage_check.py`)
- ⚠️ `f5b02c7` (2026-12-26) — fix(r3-b7): chain ensure_fx_reference_tables task before Metric View SQL deploy for greenfield environments (`resources/orders_metrics_deploy.job.yml`)
- ⚠️ `78421e1` (2026-12-26) — fix(r3-b6): schedule orders_medallion_orchestrator daily 06:00 BRT, add parameterized email_notifications, fail FinOps job on ALERT/NO_DATA (`resources/orders_finops_billing.job.yml, resources/orders_fx_ptax_sync.job.yml, resources/orders_metrics_deploy.job.yml, resources/orders_quality_job.job.yml, src/databricks_factory/finops/billing_usage_check.py`)
- ⚠️ `1877791` (2026-12-26) — fix(r3-b5): build apps/orders_bi_app inside deploy-databricks-app.sh and fail if dist is missing (`apps/factory_portal/deploy-databricks-app.sh`)
- ⚠️ `363b2a7` (2026-12-26) — fix(r3-b4): regenerate Genie bundle & JSON-LD with BRL measures, add multi-currency instruction, and fail validate/CI on export drift (`ontology/genie_space_bundle.json, ontology/orders_ontology.jsonld`)
- ⚠️ `4fdb63c` (2026-12-26) — fix(r3-b3): block multi-currency summation in Power BI TMDL (original & rebuilt) and HTML demo (`src/databricks_factory/metrics/metric_parity.py`)
- ⚠️ `fe524d6` (2026-12-26) — fix(r3-b2): enforce strict ISO order_date format and quarantine negative gross_amount and discount_amount (`src/databricks_factory/contracts/orders_contract.yaml, src/databricks_factory/pipelines/orders_sdp.py, src/databricks_factory/transformations/orders_medallion.py`)
- ⚠️ `032e470` (2026-12-26) — fix(r3-b1): parse updated_at as UTC timestamp in Spark & Python and quarantine invalid timestamps (`src/databricks_factory/pipelines/orders_sdp.py, src/databricks_factory/transformations/orders_medallion.py`)
- ⚠️ `4fdb694` (2026-12-26) — chore(r3-part-a): ruff lint cleanup (re.DOTALL, narrow exception catch, subprocess check) (`src/databricks_factory/metrics/bcb_ptax_sync.py`)
- ⚠️ `fb4874e` (2026-12-26) — fix(r3-a7): reconcile gross_revenue, net_revenue, completed_orders and enforce contract PK, not_null, statuses & currencies in DQ gate (`src/databricks_factory/quality/dq_runner.py`)
