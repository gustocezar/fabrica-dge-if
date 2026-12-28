# NODE-017 Verification

Node: B5: Portal cloud-safe (FACTORY_STATE_DIR, npx --no-install, capabilities, propose-pr real)
Verified: 2026-12-27T14:52:05.090Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r4_b5_portal_cloud_paths_and_pr.py: satisfied
  - EVD-001 [command]: bash -lc PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r4_b5_portal_cloud_paths_and_pr.py passed
    - Artifact: artifacts/EVD-001-command.json
