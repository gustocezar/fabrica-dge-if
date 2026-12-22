# NODE-003 Verification

Node: Executar Data Quality Gate & Reconciliacao Financeira (L2)
Verified: 2026-12-22T18:13:10.296Z

## Required evidence

- dq_runner.py: satisfied
  - EVD-001 [command]: .venv/bin/python src/databricks_factory/quality/dq_runner.py --contract src/databricks_factory/contracts/orders_contract.yaml passed
    - Artifact: artifacts/EVD-001-command.json
