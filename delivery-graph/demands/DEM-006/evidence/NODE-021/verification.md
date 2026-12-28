# NODE-021 Verification

Node: A3-A4: Fallback FX <=7d no orquestrador e politica para pedidos >730d
Verified: 2026-12-28T02:16:40.237Z

## Required evidence

- PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_a3_fx_cached_fallback.py tests/test_r5_a4_fx_old_orders_policy.py: satisfied
  - EVD-001 [command]: env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_r5_a3_fx_cached_fallback.py tests/test_r5_a4_fx_old_orders_policy.py passed
    - Artifact: artifacts/EVD-001-command.json
