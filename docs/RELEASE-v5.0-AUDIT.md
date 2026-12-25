# Relatório Factual de Maturidade & Remediação de Auditoria — v5.0.0

**Data:** `2026-12-25`  
**Repositórios:** `fabrica-dge-if` (privado) e `fabrica-edd-converge` (privado)  
**Baseline de testes:** `40 passed` → **Release v5.0.0:** `80 passed` (`+40` testes determinísticos TDD) + `ruff check src tests` (0 erros) + `gitleaks v8.30.1` (`no leaks found`) + Linux Docker QA (`12/12` gates).

---

## Matriz de Remediação (Itens 1–16 + Privacidade)

| Item | Correção Aplicada | Comprovação Executada |
|---|---|---|
| **Item 1** | `verify_five_way_on_official_dataset` em `scripts/genie-parity-validator.py` cruza as 5 pontas sobre a mesma massa oficial (`main.orders_medallion_dev.gold_orders_daily`: `BR=11655`, `US=6165`, `MX=3600`, total `21420.0`), mantendo contagens locais (`103`) e ao vivo (`9`) separadas | `tests/test_item1_official_dataset_5way.py` |
| **Item 2** | `metric_parity.py` avalia expressões DAX/UC reais (`_eval_dax_measure` e `_eval_uc_measure`) e valida `window` (`cumulative`, `trailing N day(s)`, rejeitando não suportadas) | `tests/test_item2_metric_parity_mutations.py` (3 mutações reprovam) |
| **Item 3** | `genie-parity-validator.py` reprova (exit 1) quando prova ao vivo está ausente, falhada ou vencida (`--max-age-days 7` padrão) e separa comparações locais e live | `tests/test_item3_genie_strict_proof.py` |
| **Item 4** | `orders_sdp.py` usa Lakeflow Auto CDC (`keys=["order_id"]`, `sequence_by="updated_at"`, SCD Type 1), validações completas, `pathGlobFilter="*.json"` e tabela `silver_orders_quarantine` com `_quarantine_reason` | Local: `tests/test_item4_sdp_auto_cdc_and_quarantine.py`; Ao vivo no Databricks (`dbx-workshop`, Update `e4049385-956f-4931-9b70-96a3979c283b` + replay duplicado: `bronze=25`, `silver=12`, `quarantine=1`, `gold=21420.0`) |
| **Item 5** | `dq_runner.py --mode tables` lê Bronze, Silver, Gold e Quarentena no Unity Catalog, checando cap `<= 5%`, conciliação Silver↔Gold, ausência de PII e SLA 24h | Local: `tests/test_item5_dq_runner_tables_mode.py`; Ao vivo no Databricks (`dbx-workshop`, Job Run `570554716891429` `TERMINATED SUCCESS`, `passed: true`, `freshness_age_hours: 0.0641`) |
| **Item 6** | Corrigido `IFS=$'\x1f'` e diff `main` em `scan-secrets.sh`; `gitleaks v8.30.1` bloqueante com `fetch-depth: 0` no GitHub Actions e Azure Pipelines | `tests/test_item6_secrets_scanner.py` + `gitleaks git --exit-code 1` |
| **Item 7** | Validação de `Origin` em `POST`, escape POSIX (`shellQuote`), trilha `approved_by`/`approved_at`, bind `127.0.0.1:` no `docker-compose.yml` e RBAC configurável (`PORTAL_ENFORCE_RBAC`, `PORTAL_EXECUTOR_GROUPS`, `PORTAL_APPROVER_GROUPS`) | `tests/test_item7_portal_security_hardening.py` |
| **Item 8** | Removida paridade fixa; API retorna HTTP `503` se Databricks configurado falhar; `GOLD_ROWS` restrito a modo demonstração com banner explícito | `tests/test_item8_parity_and_503.py` |
| **Item 9** | Parametrização `dev`/`hml`/`prod` via `scripts/resolve-target-config.py`, `warehouse_id` obrigatório sem valores inventados e volume exclusivo `portal_state` | Local: `tests/test_item9_target_parametrization.py`; Ao vivo: volume `main.orders_medallion_dev.portal_state` criado, estado copiado sem apagar origem e App reimplantado (`RUNNING`) |
| **Item 10** | Governança cambial *fail-closed* em `src/databricks_factory/metrics/fx_normalization.py` (moeda base `USD`, fonte `main.reference_fx.ecb_bcb_daily_rates`) | `tests/test_item10_currency_fx_governance.py` |
| **Item 11** | 4 tags obrigatórias exigidas em todos os pipelines/jobs pelo `finops_gate.py` + `billing_usage_check.py` sobre `system.billing.usage` (alerta >= 80%, falha > 100%) | Local: `tests/test_item11_finops_tags_and_billing.py`; Ao vivo: consulta em `system.billing.usage` (`CC-DATA-ANALYTICS` = `0.0000 DBUs`, `status: "OK"`) |
| **Item 12** | Ano YTD derivado dinamicamente do ano mais recente nos dados/Metric View (sem `2026` fixo) | `tests/test_item12_ytd_dynamic_year.py` |
| **Item 13** | Dependências fixadas (`pytest==9.1.1`, `pyyaml==6.0.3`, `pbixray==0.15.6`, `ruff==0.17.8`, `gitleaks==8.30.1`, `task-spec` SHA `f0278999...`), `ruff`, DABs validate, Docker QA e Cockpit EDD Node 22 (`62/62` Vitest) no CI | `tests/test_item13_ci_hardening.py` + GitHub Actions verdes nos 2 repos |
| **Item 14** | Corrigidos 11 erros strict-null em `apps/orders_bi_app/src/App.tsx`; evidências suplementares `EVD-002` anexadas a `NODE-006` (`pytest`) e `NODE-007` (`tsc --noEmit && vite build`) sem reescrever `EVD-001` | `npx dge validate` + `npx tsc --noEmit && npm run build` (0 erros) |
| **Item 15** | Primeira demanda completa registrada em `fabrica-edd-converge/tasks/TASK-001-orders-sdp-auto-cdc-quarantine.md` e validada até execução ao vivo no Databricks | `tasks/TASK-001-orders-sdp-auto-cdc-quarantine.md` |
| **Item 16** | Decisão arquitetural: mantidos os dois repositórios autocontidos e independentes para clonagem direta sem dependência de pacote privado externo | Documentado neste release |
| **Privacidade** | Removidos URL real de workspace, IDs reais de Warehouse/App/Genie, e-mail pessoal e caminhos locais dos arquivos rastreados; ambos os repositórios configurados como `PRIVATE` | `tests/test_privacy_sanitization.py` + `gh repo view` (`isPrivate: true`) |
