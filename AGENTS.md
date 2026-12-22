# AGENTS.md — Fábrica Agêntica DGE-IF (Databricks)

Este repositório segue o **Framework DGE-IF** com foco em **Databricks (DABs + Serverless + Medallion)**.

- **Skills instaladas:** `.agents/skills/` e `.github/skills/` (`intentwise`, `dge-*`, `whyloom`, `ultrathink`, `code-review`, `simplify`, `archflow*`, `brief-spec`, `outcome-brief`, `session-checkpoint`).
- **Especialistas:** `.github/agents/databricks-specialist/` + especialistas da Copilot Collection.
- **CLIs locais:** `npx dge ...`, `.venv/bin/whyloom ...`, `.venv/bin/brief-spec ...`, `.venv/bin/python -m pytest`.
- **Regra áurea:** nunca edite `delivery-graph/demands/` manualmente (use `npx dge`), nunca implemente antes de aprovar o contrato Intentwise e sempre grave provas físicas `L1–L3`.
