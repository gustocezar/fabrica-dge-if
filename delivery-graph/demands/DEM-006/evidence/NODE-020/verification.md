# NODE-020 Verification

Node: A2: Validar versao valida mais recente e valores Bronze->Silver no DQ Gate
Verified: 2026-12-28T02:16:39.641Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_a2_bronze_silver_value_and_cdc_integrity.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_a2_bronze_silver_value_and_cdc_integrity.py passed
    - Artifact: artifacts/EVD-001-command.json
