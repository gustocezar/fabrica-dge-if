# NODE-010 Verification

Node: A3-A4: Limite de idade FX no join da Gold e encadeamento FX->SDP no orquestrador
Verified: 2026-12-27T14:25:19.141Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r4_a3_a4_fx_age_and_orchestrator.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r4_a3_a4_fx_age_and_orchestrator.py passed
    - Artifact: artifacts/EVD-001-command.json
