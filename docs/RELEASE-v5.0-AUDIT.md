# Relatório Factual de Auditoria — Rodada 1 & Rodada 2 (Partes A e B + Validação Ao Vivo)

**Data:** `2026-12-26`  
**Repositórios:** `fabrica-dge-if` (privado) e `fabrica-edd-converge` (privado)  
**Regra de evidência:** somente fatos comprovados por comando executado constam como verificados; qualquer item sem execução comprovada está explicitamente marcado como **não verificado**.

---

## Status por Item (Itens 1–16 + Privacidade)

| Item | Estado Atual | Comprovação Executada / Pendências Reais |
|---|---|---|
| **Item 1 (B8)** | Verificado local e ao vivo (`dev`) | `verify_five_way_on_official_dataset` identifica a massa offline como **cópia estática** (`static_snapshot_copy`, 9 linhas de `gold_orders_daily`, `BR=11655`, `US=6165`, `MX=3600`). Execução `--live` em `2026-12-26T13:11:24Z` leu `main.orders_medallion_dev.gold_orders_daily` ao vivo e comprovou `matches_static_copy: true` (`9/9` linhas idênticas, `differences: []`). |
| **Item 2** | Verificado local | `metric_parity.py` avalia expressões DAX/UC reais e valida `window` (`tests/test_item2_metric_parity_mutations.py`). |
| **Item 3 (B2)** | Verificado local e ao vivo | `genie-parity-validator.py` reprova prova ausente, falhada, vencida (`--max-age-days 7`) ou futura (`FUTURE_TIMESTAMP`, `tests/test_r2_b2_b8_genie_future_and_live_gold.py`). Prova renovada ao vivo em `2026-12-26T13:11:24Z` (`115` locais 4-way + `9` ao vivo Genie, diff máx `0.003878%`, válida até `2027-01-02T13:11:24Z`). |
| **Item 4 (A2/A3)** | Verificado em Spark local e ao vivo (`dev`) | Transformações reais de `orders_sdp.py` extraídas em funções DataFrame (`build_silver_orders_*`, `build_gold_*`), `simulate_sdp_pipeline` removida, `gross_amount` nulo/ausente em quarentena e `discount_amount` nulo/ausente = `0.0` em Spark e Python (`tests/test_r2_a2_a3_sdp_spark_real.py`). Job ao vivo `orders_medallion_orchestrator` (Run `<REDACTED_RUN_ID>`): `TERMINATED SUCCESS` (`bronze=25`, `silver=12`, `quarantine=1 [4%]`, `gold=9`, `gold_orders_daily=9`, `net=21420.0`). |
| **Item 5 (A4)** | Verificado em Spark local e ao vivo (`dev`) | `dq_runner.py --mode tables` usa agregações Spark (sem `df.collect()`), confere também `gold_orders_daily`, concilia por `(order_date, currency)` e `(order_date, country_code)`, mede freshness só por `_ingested_at` e reprova idade negativa (`tests/test_r2_a4_dq_tables_spark_hardening.py`). Executado ao vivo no Run `<REDACTED_RUN_ID>`: `passed=true`, `mismatches=[]`, `freshness_age_hours=14.23h <= 24.0h`. |
| **Item 6** | Verificado local e CI | `scan-secrets.sh` corrigido + `gitleaks v8.30.1` bloqueante com `fetch-depth: 0` (`tests/test_item6_secrets_scanner.py`). |
| **Item 7 (A5)** | Verificado local e ao vivo (`dev` Databricks Apps) | `apps/factory_portal/server/index.mjs` resolve grupos no servidor via SCIM `Me`, ignora cabeçalhos de papel enviados pelo cliente, valida `Origin` com suporte a `x-forwarded-host` do Databricks Apps, aplica default-deny em todas as rotas `POST` e ativa `PORTAL_ENFORCE_RBAC="1"` (`tests/test_r2_a5_portal_rbac_server_side.py`). Testado ao vivo em `fabrica-dge-portal-dev`: cross-origin → `HTTP 403 ORIGIN_FORBIDDEN`; same-origin com `X-Portal-Role: data-platform-leads` forjado (sem grupo) → `HTTP 403 RBAC_FORBIDDEN`; após criação dos grupos `data-platform-engineers` e `data-platform-leads` no workspace e inclusão do usuário, SCIM `Me` liberou `POST /api/portal/action` com `HTTP 200`. |
| **Item 8 (B3/B4)** | Verificado local e ao vivo (`dev`) | HTTP `503` quando Databricks configurado falha; expiração de 7 dias e bloqueio de timestamp futuro nos dois apps; `orders_bi_app` rotula `"Paridade (dados de exemplo)"` quando KPIs são ao vivo; removido `112/112` fixo do Portal, `USER-PLAYBOOK.md` e `docs/architecture/` (`tests/test_r2_b3_b4_portal_and_bi_parity_honesty.py`). |
| **Item 9 (A1)** | Verificado local e ao vivo (`dev`) | `resources/orders_metrics_deploy.job.yml` aponta para SQL renderizado por target sem `${` (`tests/test_r2_a1_metric_view_job_sql.py`), com volume exclusivo `portal_state`. `databricks bundle validate --strict` (`Validation OK!` em ambos os repos) + Run ao vivo `<REDACTED_RUN_ID>` (`orders_metrics_deploy`: `TERMINATED SUCCESS`) + query ao vivo na Metric View (`BR=11655`, `US=6165`, `MX=3600`). |
| **Item 10 (A6)** | Verificado local e ao vivo (`dev` — BRL via BCB PTAX) | Tabela governada `main.reference_fx.bcb_ptax_daily_rates` e view `main.reference_fx.bcb_ptax_latest_rates` sincronizadas ao vivo pelo job agendado `orders_fx_ptax_sync` (Run `<REDACTED_RUN_ID>`, `TERMINATED SUCCESS`: `USD=5.6779 BRL [BCB_PTAX_OLINDA]`, `MXN=0.28336 BRL [ECB_FRANKFURTER_CROSS_TO_BRL]`, `BRL=1.0`). Metric View `orders_executive_metrics` atualizada ao vivo com join `dim_fx_ptax` (Run `<REDACTED_RUN_ID>`, `TERMINATED SUCCESS`) expondo `Gross/Net/Discount/Average Ticket (BRL)` (`total_net_brl = R$ 47.679,35` sobre `10` pedidos). APIs e UIs mantêm `summary.netRevenue = null` para moedas nativas mistas (bloqueio A6) e exibem `consolidatedBrl` em `R$` (`tests/test_r2_item10_bcb_ptax_brl_consolidation.py`). |
| **Item 11 (B1)** | Verificado local e ao vivo (`dev`) | 4 tags obrigatórias exigidas em todos os recursos pelo `finops_gate.py`. `billing_usage_check.py` filtra por `custom_tags['environment']`, usa janela exata de `days * 24 HOURS`, trata `0` registros como `NO_DATA` (nunca `OK`), está agendado em `resources/orders_finops_billing.job.yml` e exercitado no CI (`tests/test_r2_b1_finops_billing_hardening.py`). Executado ao vivo no Run `<REDACTED_RUN_ID>` (`TERMINATED SUCCESS`): confirmou propagação das tags em `system.billing.usage.custom_tags` com `10` registros reais, `0.2125 DBU` (`0.85%` de `25 DBU`) e `\$0.07438` (`0.02%` de `\$300`, `no_data=false`, `status="OK"`). |
| **Item 12** | Verificado local e ao vivo | Ano YTD derivado dinamicamente dos dados/Metric View (`tests/test_item12_ytd_dynamic_year.py`). |
| **Item 13 (B5)** | Verificado local e CI (com secrets OAuth M2M configurados) | `ruff`, `pytest` (`pyspark==4.0.5`), dependências fixas, `billing_usage_check`, Docker QA 12/12 e Cockpit EDD Node 22 ativos no CI. Service Principal dedicado `fabrica-ci-dabs-validator` criado com OAuth M2M e secrets `DATABRICKS_HOST`, `DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET` e `DATABRICKS_WAREHOUSE_ID` configurados nos dois repositórios privados (e `workspace.profile` removido de `databricks.yml`) para execução real de `databricks bundle validate --strict` no GitHub Actions. |
| **Item 14 (B6)** | Verificado local (`fabrica-dge-if`) | `apps/orders_bi_app/src/App.tsx` compilado (`tsc --noEmit && vite build`). Evidências autênticas `EVD-003` geradas via CLI `npx dge evidence run` para `NODE-006` e `NODE-007` preservando `EVD-001`/`EVD-002` + `npx dge validate` (`tests/test_r2_b6_dge_cli_evidences.py`). |
| **Item 15 (B7)** | Verificado local (`fabrica-edd-converge`) | `tasks/done/T-20261226-orders-sdp-auto-cdc-quarantine.md` validado via `./bin/taskspec validate`, `./bin/taskspec dod`, selado com HMAC (`gate --stamp`, `TIER=1`), holdout PySpark dedicado (`tests/holdouts/test_orders_sdp_cdc_quarantine_holdout.py`) e aceite independente (`accept --stamp`, `ACCEPTED=1`, `tests/test_r2_b7_taskspec_real_flow.py`). |
| **Item 16** | Decisão documentada | Mantidos os dois repositórios autocontidos e independentes. |
| **Privacidade** | Verificado local | URLs/IDs reais de workspace, warehouse, App, Genie, e-mail pessoal e caminhos locais ausentes da árvore rastreada (`tests/test_privacy_sanitization.py`); ambos os repositórios configurados como `PRIVATE`. |

---

## Rodada 3 (`v5.2.0` — Partes A [A1–A7], B [B1–B11] e Validação Ao Vivo `dev`)

| Escopo | Estado Atual | Evidência Verificada |
|---|---|---|
| **A1–A4 (FX Histórico 730d, MXN sem fallback `0.29`, Moedas Permitidas, PySpark YAML + `MERGE`)** | Verificado local e ao vivo (`dev`) | `orders_fx_ptax_sync` (Run `<REDACTED_RUN_ID>`): `501` cotações históricas USD (`BCB_PTAX_OLINDA`) + `511` MXN (`ECB_FRANKFURTER_CROSS_TO_BRL`), idade `2d <= 7d`. Join *as-of* gravado em `gold_orders_daily`; Metric View `orders_executive_metrics` ao vivo devolveu `US: 32.845,53`, `BR: 11.655,00`, `MX: 1.079,33` (`consolidatedBrl.netRevenue = 45.579,86`, `isExampleRates: false`, `summary.netRevenue: null`). |
| **A5–A7 (`NaN`/`Infinity`, Allowlist PII Silver+Quarentena, Contrato/3 Medidas no DQ Gate)** | Verificado em Spark local e ao vivo (`dev`) | Auditoria pré-refresh em `bronze_orders_raw` confirmou `0` registros com `_rescued_data` preenchido; full refresh SDP (`<REDACTED_UPDATE_ID>`) removeu `_rescued_data` da Silver/Quarentena e converteu `updated_at` para `TIMESTAMP`. `orders_medallion_orchestrator` (Run `<REDACTED_RUN_ID>`): **13/13 checks `true`**, `unexpected_columns: {}`, `contract_violations: 0`, `mismatches: []`. |
| **B1–B5 (UTC `TIMESTAMP`, Regras Negativas, Power BI `HASONEVALUE`, Genie Drift CI, Build no Deploy)** | Verificado local, CI e ao vivo (`dev`) | `updated_at` UTC, `order_date` ISO estrita, quarentena de valores negativos, DAX bloqueando soma multimoneda (`HASONEVALUE`), `ontology-engine.py validate` barrando drift no CI e `deploy-databricks-app.sh` compilando `orders_bi_app/dist` no deploy (`<REDACTED_APP_DEPLOYMENT_ID>`, 4/4 ações do Portal `HTTP 200 ok=true`). |
| **B6–B11 (Agendamento 06:00 BRT, `alert_email`, Encadeamento FX→MV, FinOps `DBU`, `bundle validate dev/hml/prod`, Textos)** | Verificado local, CI e ao vivo (`dev`) | `orders_metrics_deploy` (Run `<REDACTED_RUN_ID>`) encadeou FX → Metric View (`TERMINATED SUCCESS`); `orders_finops_billing_monitor` (Run `<REDACTED_RUN_ID>`) retornou `status="OK"` (`1.3938 DBU` em 24h, `\$0.4878` em 30d); CI validou `dev`, `hml` e `prod` (`Run 52014586657` DGE-IF / `Run 52014591626` EDD — ambos `success`). |
| **Execução ao vivo em `hml` e `prod`** | **não verificado** | Validado apenas estaticamente via `resolve-target-config.py` e `databricks bundle validate --strict` no CI; deploy e execução de jobs ocorreram somente em `dev`. |
| **Renovação ao vivo de `GENIE-PARITY-PROOF.json`** | **não executado nesta rodada** | Preservado intacto pela Regra 5 da Rodada 3 (`diff = 0` linhas); prova vigente válida até `2027-01-02T13:11:24Z`. |


## Rodada 4 (`v5.3.0` — `main` + Hotfix Serverless FX PR #2)

| Bloco | Status | Evidência Factual |
| :--- | :--- | :--- |
| **Governança Pré-Código (Regra 2)** | Verificado local e CI | DGE-IF: `DEM-003`/`IW-003` (`REQ-008..014`, `NODE-009..013`) e `DEM-004` (`[RETROATIVO]`) + `DEM-005`/`IW-004` (`REQ-015..020`, `NODE-014..018`, `18/18 done`, `IW-003`/`IW-004` `VALID` em `completed/`). EDD: 11 Task-Specs HMAC seladas `TIER=1` pré-código (`6` Parte A + `5` Parte B), todas mantidas com `accepted: false` para aceite independente. |
| **A1–A7 (Integridade de Dados, FX 7d no join, ISO/PII, Paridade 127+16 puladas, `alert_email`)** | Verificado local (PySpark 4.0.5), CI e ao vivo (`dev`) | `dq_runner.py` valida aritmética BRL vs. `bcb_ptax_daily_rates` e completude Bronze → Silver/Quarentena; `build_gold_orders_daily` aplica `max_fx_age_days=7`; `orders_quality_job.job.yml` encadeia FX → SDP; ISO estrito + limite futuro + motivo categórico + máscara de e-mail; `bi-e2e-reconciliation.py` reporta `127` comparações executadas (`99` nativas + `28` BRL) separadas das `16` puladas B3; `alert_email` sem default `example.com` (reprovado em `hml`/`prod`). |
| **B1–B6 (Ledger Retroativo, Flow Gate CI, Auditoria Evidências DGE, Status Semanal, Portal Cloud/PR, Decks `v5.3.0`)** | Verificado local e CI | `docs/RETROACTIVE-WORK-LEDGER.md`; `validate-factory-flow-gate.py` e `validate-dge-evidences.py --rerun` (`10/10` reexecutados no CI); `generate-weekly-status.py` lê `tasks/_state.yaml` no EDD com marco dinâmico e commits sem ID; Portal varre `FACTORY_STATE_DIR`, usa `npx --no-install`, expõe `capabilities` (`HTTP 501`) e lista arquivos reais no PR; `spec_version: "5.3.0"` mantendo tag `v5.2.0` imutável (`e5edd9b` DGE-IF / `54acdb3` EDD pós-reescrita) e `/apresentacoes` sincronizado. |
| **CI Pós-Merge na `main` (`v5.3.0`) + Hotfix FX `VALUES` Batching (PR #2)** | Verificado no GitHub Actions (`2/2` checks cada) | `main` (`v5.3.0`): DGE-IF Run `52195848075` (`success`, L1/L2 + Docker QA) e EDD Run `52195868354` (`success`, L1/L2 `5m45s` + Docker QA `5m20s`). Hotfix Serverless `fix/fx-merge-values-batching` (elimina `java.lang.StackOverflowError` no `MERGE` de 730d trocando `UNION ALL` por lotes `VALUES` ≤ 200 linhas): PR #2 DGE-IF Run `52198419371` (`success`, `187` pytest) e EDD Run `52198427398` (`success`, `189` pytest). |
| **Validação Ao Vivo no Databricks (`dev` / `dbx-workshop`)** | Verificado ao vivo (`dev`) | Portal `fabrica-dge-portal-dev` (`<REDACTED_APP_DEPLOYMENT_ID>`) = **`RUNNING`** (`portal_state` `WRITE_VOLUME` + OBO `sql`); `orders_metrics_deploy` (Run `<REDACTED_RUN_ID>`) = **`SUCCESS`** (`499` USD + `510` MXN, idade `4d <= 7d`); consulta SQL `MEASURE()` na Metric View confirmou `BR=R$11.655,00`, `MX=R$1.079,33`, `US=R$32.845,53`; `orders_finops_billing_monitor` (Run `<REDACTED_RUN_ID>`) = **`SUCCESS`** (`0.7058 DBU` / `2.82%`, `\$1.29` / `0.43%`); `orders_medallion_orchestrator` (Run `<REDACTED_RUN_ID>`): `FX` = **`SUCCESS`**, `SDP` = **`SUCCESS`**, `DQ Gate` = **15/16 checks `true`** (reprovando apenas `freshness_within_sla_24h` porque o último lote em `dev` tinha `27.0h > 24h`, como esperado pelo contrato). |
| **Execução ao vivo em `hml`/`prod`, aceite independente EDD (`taskspec accept`) e renovação da prova da Genie** | **não verificado** | `hml`/`prod` validados apenas estaticamente via `bundle validate --strict` no CI; 11 Task-Specs da Rodada 4 mantidas com `accepted: false` para revisor independente; `docs/GENIE-PARITY-PROOF.json` preservado intacto (`diff = 0`, válido até `2027-01-02T13:11:24Z`). |

---

## Aviso de Release — Problema Conhecido em `v5.3.0` e Preparação da `v5.3.1` (Rodada 5 — A1)

> **Problema conhecido na tag `v5.3.0` (NÃO implantar `v5.3.0` em `hml`/`prod`):** as tags `v5.3.0` (`8f5c721` em `fabrica-dge-if` e `163d1a0` em `fabrica-edd-converge`) permanecem **imutáveis** e **ainda contêm** o SQL com `UNION ALL` de 730 dias em `src/databricks_factory/metrics/bcb_ptax_sync.py`, que causou `java.lang.StackOverflowError` no Spark Connect Serverless. Como o câmbio precede o pipeline de pedidos no orquestrador, instalar `v5.3.0` pode paralisar o fluxo inteiro.
>
> **Correção preparada na `v5.3.1` (`spec_version: "5.3.1"`):** a `main` já contém o hotfix de lotes `FROM VALUES` (PR #2: `40496bd` / `b83298e` no DGE-IF e `ad9b7ab` / `d953973` no EDD), somado aos consertos da Rodada 5 Partes A e B (`A1`–`A7`, `B1`–`B6`), Licença MIT em manifestos + redação de IDs reais (`DEM-008`) e kit Windows sem shell (`DEM-009`).

---

## Registro da Reescrita de Histórico (`2026-12-31`) & Tabela de Mapeamento (Rodada 6 — B5)

> **⚠️ Atenção — Clones antigos precisam ser refeitos:** em `2026-12-31`, o histórico Git dos dois repositórios passou por **reescrita de histórico** (`git filter-repo`) para remoção de IDs/metadados sensíveis antes da adoção da licença MIT. Qualquer clone local anterior a `2026-12-31` tem histórico divergente e **precisa ser refeito** (novo `git clone` limpo ou `git fetch origin --tags --force && git reset --hard origin/main`).

| Marco / Referência | Código Antigo (pré-reescrita 31/12) | Código Atual `fabrica-dge-if` | Código Atual `fabrica-edd-converge` |
| :--- | :--- | :--- | :--- |
| Tag `v5.0.0` | *(reescrito em 31/12)* | `12e746c` | `0541104` |
| Tag `v5.1.0` | *(reescrito em 31/12)* | `fdeb255` | `45d94c8` |
| Tag `v5.2.0` (e docs sync) | `3583863` / `a594034` (`eee4d56` / `1dd96bc`) | `e5edd9b` | `54acdb3` |
| Tag `v5.3.0` | `5815ed8` / `baabf99` | `8f5c721` | `163d1a0` |
| PR #2 (Hotfix FX `FROM VALUES`) | `f685ff4` / `0bbfc07` | `40496bd` (`b83298e`) | `ad9b7ab` (`d953973`) |
| Tag `v5.3.1` | *(pós-reescrita)* | `91a8371` | `4fac9ba` |
| Tag `v5.4.0` | *(pós-reescrita)* | `3d95abf` | `af9bb0a` |
| Tag `v5.5.0` | *(pós-reescrita)* | `634fc96` | `5b01a9e` |
| Tag `v5.5.1` | *(pós-reescrita)* | `06c5f27` | `7febb31` |
| Tag `v5.6.0` (Rodada 6 Partes A & B) | *(pós-reescrita)* | `309f580` | `476ea06` |
| Tag `v5.6.1` (Hub Unificado + Deck 06 + UI Polish) | *(pós-reescrita)* | `05c8af4` | `495b49a` |
| Tag `v5.6.2` (Perfis de Compliance Autônomos) | *(pós-reescrita)* | `d1e6cc1` | `8dac777` |
| Docs 6 Modelos de Instalação (`main`) | *(pós-reescrita)* | `9a90fcf` | `5d4d0fc` |

---

## Fechamento Factual `v5.3.1` (`2026-12-31` — Validações Ao Vivo & Prontidão)

| Frente | Estado Factual (`2026-12-31`) | Comprovação / Motivo Exato |
| :--- | :--- | :--- |
| **Bundle `dev`, `hml` e `prod` (`--strict`)** | **Verificado ao vivo (`dbx-workshop`) — 3/3 `Validation OK!`** | Adicionado `targets.prod.workspace.root_path: /Workspace/Users/${workspace.current_user.userName}/.bundle/${bundle.name}/${bundle.target}` em `databricks.yml` (sem e-mail pessoal). `databricks bundle validate --strict` passou com **0 erros e 0 warnings** para `dev`, `hml` e `prod`. |
| **Renovação Ao Vivo da Genie (`--live`)** | **Bloqueada pela plataforma `dbx-workshop` (não renovada hoje)** | `scripts/genie-parity-validator.py` atualizado para auto-redigir `conversation_id`, `message_id` e `statement_id`. Tentativa ao vivo em `2026-12-31` falhou no workspace `dbx-workshop` porque o `Serverless Starter Warehouse` (`STOPPED`) retornou `Error: Cannot create the resource, please try again later.` Prova vigente em `docs/GENIE-PARITY-PROOF.json` preservada intacta (válida até `2027-01-02T13:11:24Z`). |
| **Execução de Dados Ao Vivo em `hml` e `prod`** | **Não executada (bloqueio de conta/UI `dbx-workshop`)** | Criação de `hml_analytics` via CLI retornou `Default Storage is enabled in your account. You can use the UI to create a new catalog using Default Storage` e o Serverless SQL Warehouse retornou `Cannot create the resource, please try again later.` |
| **Aceite das Task-Specs EDD & Tag `v5.3.1`** | **Concluído sob autorização do owner (`single-maintainer`)** | Todas as Task-Specs pendentes no `fabrica-edd-converge` tiveram os evals reexecutados e o aceite selado (`./bin/taskspec accept --stamp`) mediante autorização explícita do proprietário em `2026-12-31` (contexto transparente de *single-maintainer*, não segundo revisor externo); `check-edd-release-readiness.py` = `ok: true` (`0` bloqueantes). |
| **Licença MIT, Redação de IDs e Histórico Git** | **Verificado local e CI** | Licença MIT declarada em `LICENSE`, `pyproject.toml` e todos `package.json`; todos os IDs reais de execução redigidos; histórico Git antigo higienizado com `git filter-repo` sob autorização expressa do usuário. |

---

## Fechamento Factual `v5.4.0` (`2026-12-31` — Hardening Completo de Migração Power BI: Blocos 1, 2 e 3 + Orquestrador E2E)

| Bloco / Frente | Estado Factual (`2026-12-31`) | Evidência Reexecutável |
| :--- | :--- | :--- |
| **Bloco 1 (P0) — Proveniência SHA-256, Contexto/Bookmarks, Executor SQL Windows e Preflight Git** | **Verificado local + CI 2/2 GREEN (PR #9)** | `src/databricks_factory/powerbi/{provenance,layout_context,dbx_sql_executor}.py`, `scripts/{dbx-sql-executor,preflight-check}.py`, `tests/test_p0_*.py`. |
| **Bloco 2 (P1) — Tradutor DAX Multi-Tabela, Power Query M Dinâmico, Linhagem Tipada e Taxonomia Anti-Falso-Positivo** | **Verificado local + CI 2/2 GREEN (PR #10)** | `src/databricks_factory/powerbi/{dax_translator,powerquery_m,lineage_validator,homologation_taxonomy}.py`, `scripts/pbi-dax-homologator.py`, `tests/test_p1_*.py`. |
| **Bloco 3 (P1/P2) — Slicers Simultâneos, Bookmarks como Estado, Matriz >50k e Preview HTTP UTF-8 (`127.0.0.1`)** | **Verificado local + CI 2/2 GREEN (PR #11)** | `src/databricks_factory/powerbi/{interactive_filters,bookmark_controller,matrix_pagination,preview_server}.py`, `scripts/pbi-preview-server.py`, `tests/test_p2_*.py`. |
| **Orquestrador E2E (`scripts/pbi-migration-orchestrator.py`) + Sincronia `v5.4.0`** | **Verificado local + CI (PR #12)** | Encadeia P0+P1+P2 em uma única CLI offline-first (`tests/test_pbi_migration_orchestrator.py`, `tests/test_v540_release_maturity.py`), preservando tags históricas `v5.2.0`, `v5.3.0` e `v5.3.1` imutáveis. |
| **Renovação Ao Vivo da Genie (`--live`)** | **Aguardando recuperação do Serverless Starter Warehouse (`dbx-workshop`)** | Nova tentativa em `2026-12-31 17:09 BRT` ainda retornou `Error: Cannot create the resource, please try again later.` na plataforma Databricks. Prova vigente em `docs/GENIE-PARITY-PROOF.json` permanece intacta e válida até `2027-01-02T13:11:24Z`. |

---

## Fechamento Factual `v5.5.0` (`2026-12-31` — Apache ECharts + Data Show Finanças & Seguros + Auditoria UX Usuário Novo + Portal UX + Code-Splitting)

| Frente | Estado Factual (`2026-12-31`) | Evidência Reexecutável |
| :--- | :--- | :--- |
| **React BI App + ECharts Codegen + Runbook Copilot CLI (`DEM-016`, PR #13)** | **Verificado local, navegador e CI 2/2 GREEN** | `apps/orders_bi_app` atualizado com `echarts`, `@tanstack/react-table` e `lucide-react`; `src/databricks_factory/powerbi/echarts_codegen.py` integrado em `scripts/pbi-migration-orchestrator.py`; `docs/COPILOT-CLI-MIGRATION-RUNBOOK.md` publicado (`tests/test_echarts_bi_ui_and_runbook.py`). |
| **Módulo Data Show — Vitrine Estilo Netflix Finanças & Seguros (`DEM-017`, PR #14)** | **Verificado local, navegador e CI 2/2 GREEN** | `src/databricks_factory/powerbi/data_show.py` (6 modelos + roteador PT-BR) integrado em `scripts/pbi-universal-engine.py` preservando os 4 IDs legados; vitrine React com `framer-motion` e 5 gráficos Apache ECharts (`FinanceWaterfallChart`, `MarginGaugeChart`, `InsuranceFunnelChart`, `InsuranceRadarChart`, `OperationalScatterChart`) validados com 0 erros de console (`tests/test_data_show_gallery.py`). |
| **Auditoria & Correção UX Usuário Novo (`DEM-018`, PR #15)** | **Verificado local, navegador (`1280×800`, `390×844`, Dark/Light) e CI** | 13 fricções corrigidas: Data Show compacto por padrão (`KPIs y=474px`, topo dos gráficos `y=696px`), estado vazio global `MX/2025` no topo (`y=288px`), estado vazio de filtros incompatíveis, total filtrado (`Total filtrado = 2.600`), botão `Exportar CSV`, `Copiar SQL` resiliente, contraste Tema Claro e `role="img"` + `aria-label` nos gráficos (`tests/test_datashow_first_time_ux.py`). |
| **Code-Splitting Vite + Portal UX + Flow-Gate HMAC `v2/v3` + Sync `v5.5.0` (`DEM-019`, PR #16)** | **Verificado local e CI** | `vite.config.ts` com `manualChunks` (`index` reduzido de `1,5 MB` para `272 kB`); `Factory Portal` expõe os 6 modelos Data Show no Modo C, bloqueia link placeholder do Genie, recolhe sidebar em `<=980px`, padroniza `5 Pontas` e adiciona `aria-label`; `validate-factory-flow-gate.py` aceita `hmac-sha256-v2` e `hmac-sha256-v3`; docs e apresentações sincronizados (`tests/test_v550_release_maturity.py`). |
| **Escopo ainda não verificado ao vivo na nuvem** | **Não verificado (transparente)** | Execução de dados em `hml`/`prod` e renovação ao vivo de `docs/GENIE-PARITY-PROOF.json` (válido até `2027-01-02T13:11:24Z`) seguem pendentes da disponibilidade do Serverless Warehouse no Databricks. |


---

## Fechamento Factual `v5.6.0` → `v5.6.2` (`2027-01-01` — Rodada 6, Hub Unificado & Perfis de Compliance Autônomos)

| Release | Escopo Validado | Evidência Reexecutável |
| :--- | :--- | :--- |
| **`v5.6.0` (Rodada 6 Partes A & B — PR #18)** | `A1` Tradutor DAX (CTEs multi-tabela, `\|\|`/`&&`, `DATE`, crases, sem falso `translated` validado em PySpark), `A2` Executor SQL com paginação multi-chunk + polling/cancelamento, `A3` Power Query M (múltiplos filtros + `List.Dates`), `A4` Remoção de rótulos de seguros/alturas inventadas/meta fixa 88% no Data Show (5 visões), `A5` Prévia HTML com controles ligados e reprovação de `.pbix` vazio, `A6` Gate DQ reprovando FX truncado dentro da janela de 730d, `B1`–`B5` (Integridade de aceite EDD no CI, proteção de `tests/`/`delivery-graph/`/`.intentwise/` no Flow Gate, bloqueio de `pytest` falso no validador de evidências DGE, mapeamento pós-reescrita). | DGE-IF `309f580` (CI `53165333052` `2/2` GREEN) · EDD `476ea06` (CI `53166835242` `2/2` GREEN) · Deploy DABs `dev` (`orders_medallion_orchestrator` `run_id=759542549005416`: `16/17` DQ checks PASS; apenas SLA 24h reprovado honestamente pela massa antiga). |
| **`v5.6.1` (`DEM-023` — PR #19)** | Central Unificada de Apresentações (`00-central-apresentacoes.html`), Deck 06 (12 entregáveis + fluxograma agêntico animado + guia DE/DA/AI/FDE), README moderno (`assets/macro-flow-agentic.svg`) e correção dos 4 resíduos visuais em `dev` (5 visões, `PEDIDOS & FINANÇAS`, Gauge sem sobreposição de ticks, remoção de `insurance-underwriting-funnel` no Portal Modo C). | DGE-IF `05c8af4` · EDD `495b49a` · CI `2/2` GREEN · QA visual ao vivo no navegador (`0` erros JS/HTTP). |
| **`v5.6.2` (`DEM-024` — PR #20)** | Perfis de Compliance Autônomos (`src/databricks_factory/governance/compliance_profile.py` + `scripts/configure-compliance-mode.py` + `tests/test_compliance_profiles_autonomous.py`): inicia no Perfil 1 (`standard`), auto-adapta para `no-hooks` (Windows restrito / `databricks-apps`) ou `zero-trace` (DLP/PII/read-only), arquivamento reversível `.github/hooks` ↔ `.github/hooks.disabled` e sanitização com `stdout_sha256`. | DGE-IF `d1e6cc1` (CI `53183418596` `2/2` GREEN) · EDD `8dac777` (CI `53183006312` `2/2` GREEN) · Deploy `fabrica-dge-portal-dev` exibindo `Compliance: no-hooks (auto)`. |
| **Docs 6 Modelos de Instalação (`main`)** | Inclusão dos 6 Modelos de Instalação no `README.md`, Hub `00` e Deck 06 Slide 6 filtrável (`9a90fcf` / `5d4d0fc`), com redeploy `fabrica-dge-portal-dev` (`01f20618cdba1255a96806b1535930e5`). | DGE-IF CI `53187191586` (`2/2` GREEN) · EDD CI `53187195343` (`2/2` GREEN). |

---

## Fechamento Factual `v6.0.0` (`2027-01-01` — Marco de Versão Madura, `DEM-025`)

| Frente | Estado Factual (`2027-01-01`) | Evidência Reexecutável |
| :--- | :--- | :--- |
| **QA Visual Ao Vivo no Navegador (`fabrica-dge-portal-dev`)** | **Verificado ao vivo (`0` erros JS / `0` erros HTTP `≥ 400`)** | Portal (`/`, `Compliance: no-hooks (auto)`), Orders BI App (`/bi/`, 5 visões Data Show + 3 canvas Apache ECharts + KPIs BRL `R$ 45.579,86`) e Central Unificada `00` + Deck `06` Slide 6 (*6 Modelos de Instalação*, filtro interativo `6 → 2 → 6` cards). |
| **Consolidação Documental, Blueprint, Playbook, Runbook & Decks `00`–`06`** | **Verificado local + TDD `tests/test_v600_mature_release.py`** | `factory-blueprint.yaml` (`6.0.0` + scripts operacionais registrados), `RELEASE-v5.0-AUDIT.md`, `USER-PLAYBOOK.md` (6 Modelos + Hub `00` + Deck `06`), `OPERATIONAL_RUNBOOK.md` (`v6.0.0`), `README.md`, `docs/reports/weekly/` regenerado e decks `00`–`06` UTF-8 sincronizados com `../apresentacoes/`. |
| **Prova Genie 5 Pontas (`docs/GENIE-PARITY-PROOF.json`)** | **Preservada intacta (válida por 7 dias)** | `validated_at: 2027-01-01T00:04:54Z` (válida até ~`07/01/2027 21:04` BRT); `127` comparações locais + `9` comparações ao vivo reportadas separadamente. |
| **Paginação Multi-Chunk SQL Warehouse Ao Vivo (`A2` — `dbx-sql-executor.py`)** | **Verificado ao vivo (`dbx-workshop`, `3` chunks / `15.000` linhas)** | `scripts/dbx-sql-executor.py` via UTF-8/stdin executou consulta na `orders_executive_metrics` (`3/3`) e payload grande (`range(15000)` × 800B) retornando `total_chunk_count = 3`, `rows_returned = 15000 == total_row_count`, `truncated = false`, `status = succeeded`. |
| **Orquestrador Medallion + Gate DQ `17/17` Ao Vivo (`dev`)** | **Verificado ao vivo (`3/3` tasks `SUCCESS`, `passed: true`)** | `ensure_fx_reference_tables` + `run_orders_sdp` + `run_data_quality_gate` com lote sintético `2027-01-01` em `dev`: **`17/17` checks PASS** (`bronze_input_rows: 26`, `silver_valid_rows: 13`, `quarantined_rows: 1`, `silver/gold/gold_bi_net: 22320.0`, `brl_mismatch_count: 0`, `fx_rate_mismatch_count: 0`, `unexpected_columns: {}`, `freshness_within_sla_24h: true` com `0.0234h`). |
| **Portal Unificado `v6.0.0` em Databricks Apps (`dev`)** | **Verificado ao vivo (`RUNNING`, `Traffic switched successfully`)** | `deploy-databricks-app.sh dev dbx-workshop` validado com `--smoke`, `metric_parity`, `genie-parity` e `bundle validate --strict`, servindo Portal `v6.0.0`, `Compliance: no-hooks (auto)`, Central `00` e Deck `06` Slide 6. |
| **Escopo Mantido Honestamente como `não verificado`** | **Não verificado (transparente)** | • Execução ao vivo em ambientes Databricks **`hml`** e **`prod`** (validados apenas via `databricks bundle validate --strict` e `resolve-target-config.py`; criação de catálogo `hml_analytics` depende de UI/workspace dedicado).<br>• Execução E2E do loop `cvg/` de 9 passes / `THE BARRIER` no EDD (uso atual via Task-Spec HMAC Tier 1 + autoaceite autorizado do mantenedor único). |

---

## Fechamento Factual `v6.1.0` (`2027-01-01` — Evolução Power BI: M → Unity Catalog, Data Binder & Planejador DAX Assistido, `DEM-026`)

| Frente | Estado Factual (`2027-01-01`) | Evidência Reexecutável |
| :--- | :--- | :--- |
| **Mapeador Assistido Power Query (M) → Unity Catalog (`powerquery_uc_mapper.py`)** | **Verificado local + TDD** | Extrai `Databricks.Catalogs(...)`, `Sql.Database(...)`, `Value.NativeQuery(...)` e fontes externas do `DataMashup` gerando `uc_source_suggestions.json` sempre com `status: suggested_awaiting_confirmation` (nunca auto-confirmado). |
| **Data Binder Validado (`data_binder.py` + `scripts/pbi-bind-data.py`)** | **Verificado local + TDD adversarial** | Vincula `dados.json` ou diretório de checkpoint do `dbx-sql-executor.py` em `bound_dashboard.html` (4 estilos visuais + filtros DOM + guarda multimoneda) e `BoundDashboardData.ts`, bloqueando `TRUNCATED_RESULT`, `QUERY_FAILED` e `NON_FINITE_NUMERIC_VALUE` (`NaN`/`Infinity`). |
| **Planejador Assistido de DAX Complexo (`dax_assisted_planner.py`)** | **Verificado local + PySpark 4.0.5** | Gera planos SQL revisáveis (`requires_human_approval: true`) para ponte `M:N`, CTE 2 etapas `SUMX` e janela `DENSE_RANK` (`RANKX`/`Top N`) mantendo o status original `pending` (zero aproximação silenciosa); CTE de `SUMX` validado numericamente em PySpark local (`137.0 == 137.0`). |
| **Integração no Orquestrador & Sincronia `v6.1.0`** | **Verificado local + CI** | `scripts/pbi-migration-orchestrator.py`, `factory-blueprint.yaml` (`6.1.0` + `pbi_bind_data`), `README.md`, `USER-PLAYBOOK.md`, `OPERATIONAL_RUNBOOK.md`, Portal e decks `00`–`06` (`../apresentacoes/`) sincronizados e validados por `tests/test_v610_pbi_evolution.py`. |
