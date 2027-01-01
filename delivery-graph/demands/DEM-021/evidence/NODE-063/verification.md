# NODE-063 Verification

Node: R6-A4: Remover alturas/metas inventadas e rótulos de seguros sobre pedidos no Data Show
Verified: 2027-01-01T01:29:30.293Z

## Required evidence

- env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_a4_honest_insurance_and_targets.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_a4_honest_insurance_and_targets.py passed
    - Artifact: artifacts/EVD-001-command.json
