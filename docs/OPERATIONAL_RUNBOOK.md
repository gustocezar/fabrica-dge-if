# Runbook Operacional de 1 Página — Fábrica Agêntica DGE-IF (`v6.1.0` · base `v6.0.0`)

Guia rápido de operação diária, compliance autônomo, validação pré-PR e recuperação de falhas para Engenharia de Dados, BI, IA e FDE.

---

## 1. Fluxo Diário em 6 Comandos

```bash
# 0. Verificar/aplicar perfil autônomo de compliance (inicia no Perfil 1: standard -> no-hooks -> zero-trace)
.venv/bin/python scripts/configure-compliance-mode.py --mode auto

# 1. Triagem incremental de novos arquivos brutos (0 tokens de LLM) e preflight Git
.venv/bin/python scripts/preflight-check.py --offline
.venv/bin/python scripts/intake-inventory.py delta-brief

# 2. Consultar impacto estrutural + lições aprendidas antes de codar
.venv/bin/whyloom impact <arquivo>
npx --no-install dge learnings --about "<tema>"

# 3. Rodar todos os Gates L1/L2 localmente antes do PR
.venv/bin/python scripts/validate-factory-spec.py
.venv/bin/python scripts/validate-archflow-versioning.py
.venv/bin/python scripts/validate-factory-flow-gate.py --repo-root . --base-ref main --head-ref HEAD
.venv/bin/python scripts/validate-dge-evidences.py --repo-root .
.venv/bin/python scripts/pbi-tmdl-gate.py --project-dir bi/orders_executive --strict
.venv/bin/python src/databricks_factory/finops/finops_gate.py --repo-root . --budget src/databricks_factory/contracts/finops_budget.yaml
.venv/bin/python src/databricks_factory/quality/dq_runner.py --contract src/databricks_factory/contracts/orders_contract.yaml
.venv/bin/python src/databricks_factory/metrics/metric_parity.py --repo-root .
.venv/bin/python scripts/genie-parity-validator.py --repo-root .
PYTHONPATH=src .venv/bin/python -m pytest -q
npx --no-install dge validate

# 4. Validar Databricks DABs (strict) em dev, hml e prod
databricks bundle validate --strict --target dev --var warehouse_id=<ID> --var alert_email=<EMAIL>

# 5. Consolidar aprendizados + gerar Status Semanal (Gestão + Técnico)
./scripts/compound-and-refresh.sh
.venv/bin/python scripts/generate-weekly-status.py --repo-root . --days 7
```

---

## 2. Serviços Locais, Databricks App & Interfaces

| Serviço | Comando | URL |
| :--- | :--- | :--- |
| **Portal Unificado Dual (Fábrica + Power BI + Apresentações)** | `node apps/factory_portal/server/index.mjs` *(ou `docker compose up portal`)* | http://127.0.0.1:4185/ |
| **Orders BI App (React + Data Show 5 Visões)** | `node apps/orders_bi_app/server/index.mjs` | http://127.0.0.1:4180/ |
| **Cockpit DGE-IF** | `node apps/cockpit/server/index.mjs` *(ou `npm run cockpit:dev`)* | http://127.0.0.1:4175/ |
| **Deploy Databricks Apps (1 Slot Corporativo)** | `bash apps/factory_portal/deploy-databricks-app.sh dev <PROFILE>` | `https://fabrica-dge-portal-dev-<workspace-id>.aws.databricksapps.com` |

---

## 3. Power BI-as-Code (`.pbit` / PBIP sem Abrir Desktop)

```bash
# Inspecionar .pbit com 100% de anonimização
.venv/bin/python scripts/pbi-pbit-studio.py inspect --input meu.pbit --anonymize

# Adicionar KPI DAX + cardVisual PBIR 2.15.0 (limpando SecurityBindings)
.venv/bin/python scripts/pbi-pbit-studio.py add-kpi --input meu.pbit --output meu_mod.pbit --name "KPI_Novo" --expression "DIVIDE([A], [B], 0)"

# Converter .pbit moderno para PBIP oficial (Git / Fabric Git Integration)
.venv/bin/python scripts/pbi-pbit-studio.py pbit-to-pbip --input meu.pbit --output-dir bi/meu_projeto
```

---

## 4. Troubleshooting Rápido (Resolução de Gates)

| Falha / Alerta | Causa Provável | Correção Imediata |
| :--- | :--- | :--- |
| `validate-archflow-versioning.py` exit `1` (`NEEDS_VERSIONING`) | Há um `architecture-diagram.html` na raiz ainda não arquivado | Rodar `./scripts/archive-delivery.sh DEM-<id> slides` |
| `databricks bundle validate --strict` falha em `development` | Propriedade depreciada `development: true` em recurso de pipeline | Remover do recurso; usar `targets.dev.mode: development` no `databricks.yml` |
| `finops_gate.py` falha | Pipeline `continuous: true` em dev ou tag `cost_center` ausente | Definir `serverless: true`, `continuous: false` e tags em `resources/*.yml` |
| `pbi-tmdl-gate.py` falha em `DAX_BARE_DIVIDE` ou `PBIR_BROKEN_MEASURE_REF` | Uso de `/` direto em DAX ou `visual.json` apontando para medida inexistente | Trocar `/` por `DIVIDE()` e corrigir `Property` no `visual.json` |
| `kb-staleness-warning` > 90 dias | KBs antigas em `.github/agents/*/references/` | Revisar conteúdo e atualizar `last_validated` via `/kb-revalidate` |
| `validate-factory-spec.py` falha | Novo arquivo obrigatório removido ou renomeado sem atualizar blueprint | Atualizar `docs/spec/factory-blueprint.yaml` |
