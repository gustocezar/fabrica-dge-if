# Runbook Operacional de 1 Página — Fábrica Agêntica DGE-IF (`v1.8.0`)

Guia rápido de operação diária, validação pré-PR e recuperação de falhas para Engenharia de Dados, Platform e Gestão.

---

## 1. Fluxo Diário em 5 Comandos

```bash
# 1. Triagem incremental de novos arquivos brutos (0 tokens de LLM)
.venv/bin/python scripts/intake-inventory.py delta-brief

# 2. Consultar impacto estrutural + lições aprendidas antes de codar
.venv/bin/whyloom impact <arquivo>
npx dge learnings --about "<tema>"

# 3. Rodar todos os Gates L1/L2 localmente antes do PR
.venv/bin/python scripts/validate-factory-spec.py
.venv/bin/python scripts/validate-archflow-versioning.py
.venv/bin/python scripts/pbi-tmdl-gate.py --project-dir bi/orders_executive --strict
.venv/bin/python src/databricks_factory/finops/finops_gate.py --repo-root . --budget src/databricks_factory/contracts/finops_budget.yaml
.venv/bin/python src/databricks_factory/quality/dq_runner.py --contract src/databricks_factory/contracts/orders_contract.yaml
.venv/bin/python src/databricks_factory/metrics/metric_parity.py --repo-root .
.venv/bin/python -m pytest -v
npx dge validate

# 4. Validar Databricks DABs (strict)
databricks bundle validate --strict --target dev

# 5. Consolidar aprendizados + gerar Status Semanal (Gestão + Técnico)
./scripts/compound-and-refresh.sh
.venv/bin/python scripts/generate-weekly-status.py --repo-root . --days 7
```

---

## 2. Serviços Locais & Interfaces

| Serviço | Comando | URL Local |
| :--- | :--- | :--- |
| **Cockpit DGE-IF** | `node apps/cockpit/server/index.mjs` (ou `npm run cockpit:dev`) | http://127.0.0.1:4175/ |
| **Databricks App React (`DEM-002`)** | `node apps/orders_bi_app/server/index.mjs` | http://127.0.0.1:4180/ |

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
