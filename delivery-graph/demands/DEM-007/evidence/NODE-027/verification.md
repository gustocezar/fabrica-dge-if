# NODE-027 Verification

Node: B5: Persistir .intake-inventory.json em STATE_DIR no Portal e intake-inventory.py
Verified: 2026-12-30T12:16:41.398Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_b5_portal_intake_inventory_state_dir.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_b5_portal_intake_inventory_state_dir.py passed
    - Artifact: artifacts/EVD-001-command.json
