# NODE-036 Verification

Node: P0.4: Preflight operacional e trava UNSAFE_GIT_ROOT
Verified: 2026-12-31T17:37:54.634Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_p0_4_preflight_git_root_guard.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_p0_4_preflight_git_root_guard.py passed
    - Artifact: artifacts/EVD-001-command.json
