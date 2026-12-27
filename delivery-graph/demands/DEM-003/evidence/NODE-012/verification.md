# NODE-012 Verification

Node: A6: Contagem honesta de paridade (puladas separadas) + 4 medidas BRL + docs/UI/slides
Verified: 2026-12-27T14:25:29.205Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r4_a6_parity_counts_and_brl.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r4_a6_parity_counts_and_brl.py passed
    - Artifact: artifacts/EVD-001-command.json
