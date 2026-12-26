# Relatório Factual de Auditoria — Rodada 1 & Rodada 2 (Parte A)

**Data:** `2026-12-26`  
**Repositórios:** `fabrica-dge-if` (privado) e `fabrica-edd-converge` (privado)  
**Regra de evidência:** somente fatos comprovados por comando executado constam como verificados; itens sem execução ao vivo ou pendentes da Parte B estão explicitamente marcados como **não verificado** ou **pendente**.

---

## Status por Item (Itens 1–16 + Privacidade)

| Item | Estado Atual | Comprovação Executada / Pendências Reais |
|---|---|---|
| **Item 1** | Parcial (cópia estática) | `verify_five_way_on_official_dataset` cruza as 5 pontas sobre uma **cópia estática** de 9 linhas de `gold_orders_daily` (`BR=11655`, `US=6165`, `MX=3600`), mantendo contagens locais e ao vivo separadas. Leitura dinâmica da tabela atual no modo `--live`: **pendente (B8)**. |
| **Item 2** | Verificado local | `metric_parity.py` avalia expressões DAX/UC reais e valida `window` (`tests/test_item2_metric_parity_mutations.py`). |
| **Item 3** | Verificado local (B2 pendente) | `genie-parity-validator.py` reprova prova ausente, falhada ou vencida (`--max-age-days 7`). Rejeição de `validated_at` futuro (idade negativa): **pendente (B2)**. **Prazo:** prova atual vence em `2027-01-01 20:58 UTC` (`17:58` Brasília). |
| **Item 4** | Verificado em Spark local (A2/A3); Databricks **não verificado** | Transformações reais de `orders_sdp.py` extraídas em funções DataFrame (`build_silver_orders_*`, `build_gold_*`), `simulate_sdp_pipeline` removida, `gross_amount` nulo/ausente enviado para quarentena em Spark e Python (`tests/test_r2_a2_a3_sdp_spark_real.py` com PySpark 4.0.5 local). Reexecução desta versão no Databricks: **não verificado** (aguarda autorização). |
| **Item 5** | Verificado em Spark local (A4); Databricks **não verificado** | `dq_runner.py --mode tables` usa agregações Spark (sem `df.collect()` de tabelas brutas), confere também `gold_orders_daily`, concilia por `(order_date, currency)` e `(order_date, country_code)`, mede freshness só por `_ingested_at` e reprova idade negativa (`tests/test_r2_a4_dq_tables_spark_hardening.py`). Execução desta versão no Databricks: **não verificado**. |
| **Item 6** | Verificado local e CI | `scan-secrets.sh` corrigido + `gitleaks v8.30.1` bloqueante com `fetch-depth: 0` no CI (`tests/test_item6_secrets_scanner.py`). |
| **Item 7** | Verificado local (A5); Databricks Apps **não verificado** | `apps/factory_portal/server/index.mjs` resolve grupos no servidor via SCIM `Me`, ignora cabeçalhos de papel enviados pelo cliente, aplica default-deny em todas as rotas `POST` (incluindo `/api/assessment/apply` e rotas PBI) e `apps/factory_portal/databricks.yml` ativa `PORTAL_ENFORCE_RBAC="1"` (`tests/test_r2_a5_portal_rbac_server_side.py`). Nomes finais dos grupos corporativos: **aguarda confirmação do usuário**; deploy no Databricks Apps: **não verificado**. |
| **Item 8** | Verificado local (B4 pendente) | HTTP `503` quando Databricks configurado falha; modo demonstração com banner explícito (`tests/test_item8_parity_and_503.py`). Checagem de idade da prova (7 dias) nos apps: **pendente (B4)**. |
| **Item 9** | Verificado local (A1); Databricks **não verificado** | `resources/orders_metrics_deploy.job.yml` aponta para SQL renderizado por target (`src/databricks_factory/metrics/targets/${bundle.target}/orders_executive.metric_view.sql`, sem `${` para `dev`/`hml`/`prod`, `tests/test_r2_a1_metric_view_job_sql.py`), com volume exclusivo `portal_state`. Execução ao vivo do job `orders_metrics_deploy` no Databricks: **não verificado** (aguarda autorização). |
| **Item 10** | Mitigado sem soma mista (A6); conversão FX **pendente** | APIs e UIs (`orders_bi_app` e `factory_portal`) não somam mais BRL/USD/MXN sem conversão e exibem por moeda nativa (`tests/test_r2_a6_no_mixed_currency_sum.py`). Conversão cambial na Gold/Metric View: **pendente decisão do usuário sobre moeda de referência e fonte da taxa FX**. |
| **Item 11** | Parcial (tags OK; billing **pendente B1**) | 4 tags obrigatórias exigidas em todos os recursos pelo `finops_gate.py`. Agendamento de `billing_usage_check.py`, filtro por ambiente, verificação real de `custom_tags` em serverless e tratamento de ausência de registros como "sem dados": **pendente (B1)**; medição real com carga tagueada: **não verificado**. |
| **Item 12** | Verificado local | Ano YTD derivado dinamicamente dos dados/Metric View (`tests/test_item12_ytd_dynamic_year.py`). |
| **Item 13** | Parcial (CI sem DABs ao vivo) | `ruff`, `pytest` (incl. `pyspark==4.0.5`), dependências fixas, Docker QA e Cockpit EDD Node 22 ativos no CI. **`databricks bundle validate` não rodou no GitHub Actions** por ausência do secret `DATABRICKS_HOST`: **não verificado no CI (pendente B5)**. |
| **Item 14** | Parcial (**pendente B6**) | `apps/orders_bi_app/src/App.tsx` corrigido (`npx tsc --noEmit && npm run build` sem erros). Evidências `EVD-002` de `NODE-006` e `NODE-007` precisam ser regeradas pela ferramenta `dge` sem apagar as anteriores: **pendente (B6)**. |
| **Item 15** | Rascunho (**pendente B7**) | `fabrica-edd-converge/tasks/TASK-001-orders-sdp-auto-cdc-quarantine.md` ainda não passou por assinatura HMAC, holdout próprio nem aceite independente do `taskspec`: **pendente (B7)**. |
| **Item 16** | Decisão documentada | Mantidos os dois repositórios autocontidos e independentes. |
| **Privacidade** | Verificado local | URLs/IDs reais de workspace, warehouse, App, Genie, e-mail pessoal e caminhos locais removidos da árvore rastreada (`tests/test_privacy_sanitization.py`) e ambos os repositórios configurados como `PRIVATE`. |
