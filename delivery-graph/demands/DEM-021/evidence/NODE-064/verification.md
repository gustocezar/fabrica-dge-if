# NODE-064 Verification

Node: R6-A5: Ligar/remover controles da prévia HTML e reprovar pbix vazio no orquestrador
Verified: 2027-01-01T01:31:09.884Z

## Required evidence

- env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_a5_preview_controls_and_pbix_ok.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r6_a5_preview_controls_and_pbix_ok.py passed
    - Artifact: artifacts/EVD-001-command.json
