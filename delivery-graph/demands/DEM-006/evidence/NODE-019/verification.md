# NODE-019 Verification

Node: A1: Preparar v5.3.1 e registrar problema conhecido da tag v5.3.0 sem move-la
Verified: 2026-12-28T02:16:39.072Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_a1_v531_and_v530_known_issue.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_a1_v531_and_v530_known_issue.py passed
    - Artifact: artifacts/EVD-001-command.json
