# AGENTS.md — Fábrica Agêntica DGE-IF (Databricks)

Este repositório segue o **Framework DGE-IF** com foco em **Databricks (DABs + Serverless + Medallion)**.

- **Skills instaladas:** `.agents/skills/` e `.github/skills/` (`intentwise`, `dge-*`, `whyloom`, `ultrathink`, `code-review`, `simplify`, `archflow*`, `brief-spec`, `outcome-brief`, `session-checkpoint`).
- **Especialistas:** `.github/agents/databricks-specialist/` + especialistas da Copilot Collection.
- **CLIs locais:** `npx dge ...`, `.venv/bin/whyloom ...`, `.venv/bin/brief-spec ...`, `.venv/bin/python -m pytest`.
- **Regra áurea:** nunca edite `delivery-graph/demands/` manualmente (use `npx dge`), nunca implemente antes de aprovar o contrato Intentwise e sempre grave provas físicas `L1–L3`.
- **Regra obrigatória Power BI (Windows / VS Code / Copilot — 100% Headless):**
  - **PROIBIDO** abrir ou tentar operar o Power BI Desktop ou o **Editor de Fórmulas DAX via automação de GUI** (bloqueado por políticas corporativas de segurança no Windows).
  - **OBRIGATÓRIO** fazer toda extração, alteração, criação e homologação via **arquivos no disco + scripts Python headless**: `scripts/pbi-universal-engine.py` (`extract-tmdl`, `create-from-scratch`, `edit-preserve`), `scripts/pbi-add-measure.py`, `scripts/pbi-pbit-studio.py` e `scripts/pbi-regression.py`.
  - **OBRIGATÓRIO (Paridade de Contexto de Filtros):** antes de homologar qualquer indicador entre Power BI original e réplica (HTML/React/Databricks), extraia os filtros ativos de data/página/slicer (`filter_context`) e passe `--date-start YYYY-MM-DD --date-end YYYY-MM-DD` em `scripts/bi-e2e-reconciliation.py reconcile`. Nunca compare um Power BI filtrado por período contra agregados sem filtro de data.
