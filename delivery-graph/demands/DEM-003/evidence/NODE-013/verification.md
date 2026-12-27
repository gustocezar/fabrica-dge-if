# NODE-013 Verification

Node: A7: Exigir alert_email real no deploy e bloquear example.com em hml/prod
Verified: 2026-12-27T14:25:30.198Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r4_a7_alert_email_enforcement.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r4_a7_alert_email_enforcement.py passed
    - Artifact: artifacts/EVD-001-command.json
