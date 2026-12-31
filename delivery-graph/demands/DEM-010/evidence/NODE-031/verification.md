# NODE-031 Verification

Node: Renovar prova Genie ao vivo, validar hml/prod e preparar release v5.3.1
Verified: 2026-12-31T14:03:09.986Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_genie_parity_5way.py tests/test_privacy_sanitization.py tests/test_r5_a1_v531_and_v530_known_issue.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_genie_parity_5way.py tests/test_privacy_sanitization.py tests/test_r5_a1_v531_and_v530_known_issue.py passed
    - Artifact: artifacts/EVD-001-command.json
