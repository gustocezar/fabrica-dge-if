# NODE-009 Verification

Node: A1-A2: Validar BRL/taxas e completude Bronze->Silver+Quarentena no DQ Gate
Verified: 2026-12-27T14:25:09.882Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r4_a1_a2_dq_brl_and_completeness.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r4_a1_a2_dq_brl_and_completeness.py passed
    - Artifact: artifacts/EVD-001-command.json
