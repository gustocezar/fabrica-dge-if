# Fábrica Agêntica DGE-IF — Databricks

Template operacional completo do **Framework DGE-IF** (Playbook Operacional) adaptado para **Projetos de Dados em Databricks** (DABs, Serverless Compute, Spark Declarative Pipelines, Unity Catalog e Data Quality L1–L3), com **Cockpit Web Local (React + Vite + Node)** e **Brief-Spec** para handoffs e alertas.

## Pilares instalados neste repositório
- **Governança de Intenção:** `Intentwise` (`.intentwise/`, `.github/skills/intentwise/`)
- **Memória Canônica & Impacto:** `Whyloom` (`.whyloom/`, git post-commit hook)
- **Orquestração & Provas Físicas:** `Delivery Graph / DGE` (`delivery-graph/graph.json`, `/dge-*` skills, viewer offline)
- **Deliberação, Revisão & Especialistas:** `Copilot Collection` (`/ultrathink`, `/code-review`, `/simplify`, hooks de segredos) + **`databricks-specialist`** customizado
- **Visualização Medallion:** `Archflow` (`/archflow`, `/archflow-slides`, `/archflow-walkthrough`)
- **Handoff & Alertas:** `Brief-Spec` (`Outcome Brief`, PDF/HTML/MP3, Slack/Teams)
- **Cockpit Web Local:** `apps/cockpit/` (conduz as 4 Fases do Playbook sobre os artefatos canônicos do Git)

## Início Rápido

```bash
# 1. Ativar ambiente Python local (whyloom, brief-spec, pytest)
source .venv/bin/activate

# 2. Verificar saúde da fábrica
npx dge validate
whyloom doctor
pytest -q
python src/databricks_factory/quality/dq_runner.py --contract src/databricks_factory/contracts/orders_contract.yaml

# 3. Subir o Cockpit Gráfico Local (http://127.0.0.1:4175)
npm run cockpit:dev
```

## Fluxo das 4 Fases (Playbook DGE-IF)
1. **Fase 1 (Intenção & Impacto):** salve requisitos em `docs/raw_notes/`, consulte `whyloom context` / `whyloom impact`, rode `/intentwise` e aprove com `Approve this contract, but defer implementation.`
2. **Fase 2 (Deliberação & Grafo):** opcionalmente `/ultrathink`, depois `/dge-deliver` (aprovar **Gate 1** e **Gate 2**).
3. **Fase 3 (Auditoria, Memória & Handoff):** `/dge-review`, `/dge-compound`, `whyloom learnings --changed` → `whyloom reflect` → `whyloom accept` → `whyloom validate`, e gere o `Outcome Brief` via `brief-spec`.
4. **Fase 4 (Visualização & Versionamento):** `/archflow-slides` ou `/archflow-walkthrough` e arquive via `./scripts/archive-delivery.sh DEM-<id>`.
