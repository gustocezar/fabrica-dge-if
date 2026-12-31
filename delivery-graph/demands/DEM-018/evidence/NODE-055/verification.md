# NODE-055 Verification

Node: UX Usuario Novo: Above-the-fold, Tema Claro, Copiar SQL e privacidade
Verified: 2026-12-31T22:43:16.531Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_datashow_first_time_ux.py tests/test_r2_a6_no_mixed_currency_sum.py tests/test_privacy_sanitization.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_datashow_first_time_ux.py tests/test_r2_a6_no_mixed_currency_sum.py tests/test_privacy_sanitization.py passed
    - Artifact: artifacts/EVD-001-command.json
