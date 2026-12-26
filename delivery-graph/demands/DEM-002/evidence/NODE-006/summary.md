# NODE-006 Evidence

Node: Provar paridade numerica DAX vs UC Metric View (L2)

## Items

- EVD-001 [command] satisfies `metric_parity.py + pytest`: .venv/bin/python src/databricks_factory/metrics/metric_parity.py --repo-root . passed
  - Artifact: artifacts/EVD-001-command.json
- EVD-002 [command] satisfies `metric_parity.py + pytest`: pytest tests/test_dem002_metric_view_and_app.py tests/test_item2_metric_parity_mutations.py passed (5 passed)
  - Artifact: artifacts/EVD-002-command.json
- EVD-003 [command] satisfies `metric_parity.py + pytest`: .venv/bin/python -m pytest -q tests/test_dem002_metric_view_and_app.py tests/test_item2_metric_parity_mutations.py passed
  - Artifact: artifacts/EVD-003-command.json
