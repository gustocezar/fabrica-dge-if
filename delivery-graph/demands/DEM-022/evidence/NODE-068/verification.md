# NODE-068 Verification

Node: R6-B3: Proteger tests/, delivery-graph/ e .intentwise/ no Flow Gate
Verified: 2027-01-01T15:39:57.620Z

## Required evidence

- env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_b3_flow_gate_protects_tests_and_governance.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_b3_flow_gate_protects_tests_and_governance.py passed
    - Artifact: artifacts/EVD-001-command.json
