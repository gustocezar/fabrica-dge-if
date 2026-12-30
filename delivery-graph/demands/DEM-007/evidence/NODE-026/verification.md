# NODE-026 Verification

Node: B4: Bloquear bypass python3 -c em validate-dge-evidences.py e reexecutar todas demandas nao legadas no CI
Verified: 2026-12-30T12:16:41.021Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_b4_dge_evidence_strict_command.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_b4_dge_evidence_strict_command.py passed
    - Artifact: artifacts/EVD-001-command.json
