# NODE-023 Verification

Node: A6: Quarentenar/mascarar e-mail em order_id e sanitizar status na quarentena
Verified: 2026-12-28T02:16:41.383Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_a6_order_id_email_and_status_sanitization.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_a6_order_id_email_and_status_sanitization.py passed
    - Artifact: artifacts/EVD-001-command.json
