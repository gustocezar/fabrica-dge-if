# NODE-024 Verification

Node: A7: Exigir alert_email sem default vazio no bundle e bloquear dominios de exemplo
Verified: 2026-12-28T02:16:41.974Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_a7_alert_email_required_and_domains.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_a7_alert_email_required_and_domains.py passed
    - Artifact: artifacts/EVD-001-command.json
