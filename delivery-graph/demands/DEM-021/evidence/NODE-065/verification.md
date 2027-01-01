# NODE-065 Verification

Node: R6-A6: Reprovar FX truncado dentro de 730d no gate DQ e expor contagem no status e app
Verified: 2027-01-01T15:22:39.235Z

## Required evidence

- env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_a6_dq_fx_730d_truncation.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_a6_dq_fx_730d_truncation.py passed
    - Artifact: artifacts/EVD-001-command.json
