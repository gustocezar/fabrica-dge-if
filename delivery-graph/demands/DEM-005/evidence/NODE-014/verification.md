# NODE-014 Verification

Node: B1-B2: Registro retroativo R1-R3 e gate de fluxo obrigatorio no CI
Verified: 2026-12-27T14:52:02.613Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r4_b1_b2_retroactive_and_flow_gate.py: satisfied
  - EVD-001 [command]: bash -lc PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r4_b1_b2_retroactive_and_flow_gate.py passed
    - Artifact: artifacts/EVD-001-command.json
