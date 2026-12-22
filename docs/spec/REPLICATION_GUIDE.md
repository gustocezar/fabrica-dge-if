# Guia de Replicação & Customização — Fábrica DGE-IF

Este guia mostra passo a passo como **clonar, inicializar do zero em um projeto real e adaptar** a Fábrica Agêntica DGE-IF para outro time, outro workspace Databricks ou até outra plataforma de dados.

---

## 1. Pré-requisitos Locais

| Ferramenta | Versão Mínima | Para que serve |
| :--- | :--- | :--- |
| Git | `>= 2.38` | Autoridade única de estado e hooks Whyloom |
| Node.js + npm | `>= 20.x` | CLI `delivery-graph` (`dge`) e Cockpit DGE-IF |
| Python | `>= 3.11` | `pytest`, `dq_runner`, `finops_gate`, `whyloom`, `brief-spec`, scripts |
| Databricks CLI *(opcional para L1/L3)* | `>= 0.230` (testado em `1.31.0`) | `databricks bundle validate --strict` e deploy Serverless |

---

## 2. Replicando a Fábrica em Um Novo Repositório (5 minutos)

```bash
# 1. Clonar e desvincular do remoto original
git clone https://github.com/gustocezar/fabrica-dge-if.git minha-fabrica-dados
cd minha-fabrica-dados
git remote set-url origin <URL_DO_SEU_NOVO_REPO>

# 2. Instalar dependências Node (DGE + Cockpit)
npm install
npm run cockpit:install

# 3. Criar ambiente Python local e instalar dependências do projeto
python3 -m venv .venv
source .venv/bin/activate
pip install -e . pytest pyyaml

# 4. Validar saúde integral da fábrica (incluindo Spec Blueprint)
.venv/bin/python scripts/validate-factory-spec.py
.venv/bin/python -m pytest -v
npx dge validate
```

> **Dica:** Para subir o Cockpit gráfico em seguida, rode `npm run cockpit:dev` e abra http://127.0.0.1:4175/.

---

## 3. Como Limpar o Piloto `DEM-001` para Começar um Projeto Real

O repositório vem com o piloto **`DEM-001`** concluído (`4/4 nós done`) como referência viva de estudo. Para iniciar um projeto limpo mantendo toda a estrutura da fábrica:

1. **Arquive ou remova os artefatos de exemplo de `DEM-001`:**
   - `docs/raw_notes/DEM-001-medallion-orders.md` → substitua pela nota da sua demanda `DEM-001`.
   - `.intentwise/completed/IW-001-medallion-orders.md` → mova/remova e gere seu contrato em `.intentwise/drafts/`.
   - `delivery-graph/demands/DEM-001/` e `delivery-graph/reports/DEM-001-outcome-brief.md` → remova e reinicie `delivery-graph/graph.json` via `npx dge init` (ou edite para `demands: []`).
   - `docs/architecture/v2026-12-22-DEM-001/` → remova o snapshot de exemplo.
2. **Configure o seu Workspace Databricks em [`databricks.yml`](../../databricks.yml):**
   - Troque `bundle.name`, `variables.catalog`, `variables.schema`, `variables.source_volume`, `variables.warehouse_id` e `targets.dev.workspace.profile`.
   - Valide com `databricks bundle validate --strict --target dev`.
3. **Ajuste sua Política de FinOps em [`src/databricks_factory/contracts/finops_budget.yaml`](../../src/databricks_factory/contracts/finops_budget.yaml):**
   - Defina seu `cost_center`, teto mensal de DBU/USD e limite de tokens por demanda.
4. **Se o repositório já tem código legado (Brownfield):**
   - Execute `./scripts/onboard-existing.sh` para indexar o código no Whyloom sem gastar tokens de LLM.

---

## 4. Receitas de Customização (Extension Points)

Todos os pontos de extensão abaixo também estão mapeados no blueprint [`factory-blueprint.yaml`](factory-blueprint.yaml).

### A. Trocar Databricks por Microsoft Fabric, Snowflake ou BigQuery
1. **Layer 4 (`databricks.yml`, `resources/`, `src/`):** substitua DABs pelo IaC alvo (ex.: Fabric Git Integration/Terraform, dbt + Snowflake, Dataform + BigQuery).
2. **Layer 3 (`.github/agents/` e `.github/instructions/`):** já existe um agente `microsoft-fabric-specialist` em `.github/agents/microsoft-fabric-specialist`; para Snowflake/BigQuery, copie `databricks-specialist` e adapte as regras de particionamento, clustering e governança.
3. **Layer 5 (`finops_gate.py` e `billing_queries.sql`):** substitua as regras de `serverless`/`continuous` pelas políticas de warehouse/capacity da nova nuvem.
4. **Mantenha intactos Layers 1 e 2** (Cockpit, Intentwise, Delivery Graph, Whyloom, Brief-Spec, Archflow Guard e Status Semanal) — eles são 100% agnósticos à plataforma de dados.

### B. Trocar Azure DevOps por Jira ou GitHub Issues
1. Adapte [`scripts/ado-link-sync.py`](../../scripts/ado-link-sync.py) para gravar o identificador externo (`jira_key` ou `gh_issue`) no `graph.json`.
2. Use `.github/workflows/ci-dge-if.yml` como esteira primária no GitHub Actions (ou remova `azure-pipelines.yml` se não usar Azure DevOps).
3. O Delivery Graph já suporta exportação para Linear/ADO via `npx dge sync`.

### C. Adicionar uma Nova Skill ou Agente Especialista
1. Crie uma pasta em `.agents/skills/<nome-da-skill>/SKILL.md` seguindo o padrão dos demais arquivos.
2. Se precisar de persona dedicada, adicione `.github/agents/<nome-do-agente>/` e regras automáticas em `.github/instructions/<tema>.instructions.md`.
3. Registre no [`factory-blueprint.yaml`](factory-blueprint.yaml) e rode `.venv/bin/python scripts/validate-factory-spec.py` para confirmar integridade.

### D. Ativar Notificações Slack / Teams / Webhook (Brief-Spec)
Configure a variável de webhook no seu ambiente (nunca commite no Git!) e rode:
```bash
.venv/bin/brief-spec notify delivery-graph/reports/DEM-001-outcome-brief.md --channel slack
```

---

## 5. Checklist de Validação Pós-Customização

Antes de abrir o primeiro PR na sua fábrica replicada, todos os comandos abaixo devem retornar exit code `0`:

```bash
.venv/bin/python scripts/validate-factory-spec.py
.venv/bin/python scripts/validate-archflow-versioning.py
.venv/bin/python src/databricks_factory/finops/finops_gate.py \
  --bundle databricks.yml \
  --resources resources \
  --budget src/databricks_factory/contracts/finops_budget.yaml
.venv/bin/python src/databricks_factory/quality/dq_runner.py \
  --contract src/databricks_factory/contracts/orders_contract.yaml
.venv/bin/python -m pytest -v
npx dge validate
.venv/bin/whyloom doctor
```
