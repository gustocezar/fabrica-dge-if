# NODE-053 Verification

Node: Data Show: Validacao de privacidade, UTF-8 e regressao completa
Verified: 2026-12-31T22:10:39.211Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_data_show_gallery.py tests/test_privacy_sanitization.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_data_show_gallery.py tests/test_privacy_sanitization.py passed
    - Artifact: artifacts/EVD-001-command.json
