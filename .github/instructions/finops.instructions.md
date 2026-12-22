---
name: finops
applyTo: "**/databricks.yml,**/resources/**/*.yml,**/finops/**/*,**/finops_budget.yaml"
---

# Databricks & Agentic FinOps Standards

- Default to `serverless: true` on Databricks SDP pipelines and serverless `environments` on jobs; flag classic clusters without justification.
- Keep `continuous: false` in development targets to prevent idle DBU burn.
- Ensure `src/databricks_factory/contracts/finops_budget.yaml` defines `cost_center`, `required_tags`, DBU/USD caps, and per-demand LLM token caps.
- Validate every PR with `python src/databricks_factory/finops/finops_gate.py`.
