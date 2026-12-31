# NODE-057 Verification

Node: v5.5.0 A4: Compatibilidade HMAC v2/v3 no validate-factory-flow-gate.py
Verified: 2026-12-31T23:02:23.064Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_v550_release_maturity.py tests/test_r5_b1_flow_gate_hardening.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_v550_release_maturity.py tests/test_r5_b1_flow_gate_hardening.py passed
    - Artifact: artifacts/EVD-001-command.json
