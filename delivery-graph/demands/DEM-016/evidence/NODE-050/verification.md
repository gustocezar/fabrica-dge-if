# NODE-050 Verification

Node: Runbook oficial Copilot CLI para migracao Power BI em Windows corporativo
Verified: 2026-12-31T21:29:36.187Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_echarts_bi_ui_and_runbook.py tests/test_privacy_sanitization.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_echarts_bi_ui_and_runbook.py tests/test_privacy_sanitization.py passed
    - Artifact: artifacts/EVD-001-command.json
