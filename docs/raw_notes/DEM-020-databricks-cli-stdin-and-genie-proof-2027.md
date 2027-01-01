# DEM-020 — Correção Databricks CLI `--json @-` (stdin) e Renovação Ao Vivo da Prova Genie (`2027-01-01`)

Data: 2027-01-01
Origem: Execução ao vivo no workspace Databricks (`dbx-workshop`) com Databricks CLI `v1.31.0`.

## Descoberta em teste ao vivo
- O Databricks CLI v1.x exige `--json @-` (e não `--json -`) para ler JSON via stdin em `databricks api post /api/2.0/sql/statements`.
- O defeito afetava `scripts/genie-parity-validator.py` e `src/databricks_factory/powerbi/dbx_sql_executor.py`.

## Escopo
1. Corrigir `"--json", "@-"` em `scripts/genie-parity-validator.py` e `src/databricks_factory/powerbi/dbx_sql_executor.py` com teste regressivo em `tests/test_p0_3_dbx_sql_executor_resilient.py`.
2. Executar `scripts/genie-parity-validator.py --live --profile dbx-workshop` ao vivo contra o Genie Space e `Serverless Starter Warehouse` (`RUNNING`) para renovar `docs/GENIE-PARITY-PROOF.json` e `docs/GENIE-PARITY-PROOF.md` (com auto-redação de IDs sensíveis, validade estendida até `2027-01-08`).
