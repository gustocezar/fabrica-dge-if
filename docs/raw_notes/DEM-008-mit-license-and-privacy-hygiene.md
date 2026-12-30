# DEM-008 — Licença MIT Completa e Higienização de Dados Sigilosos/Ambiente

**Solicitação do usuário (2026-12-30):**
- Garantir **Licença MIT** explícita em todos os pontos do projeto (`LICENSE`, `pyproject.toml`, `package.json`, `apps/*/package.json`, `README.md` e apresentações).
- Remover/redigir qualquer dado sigiloso, IDs reais de execuções/pipelines/jobs/runs/statements/app-deployments/conversations do workspace Databricks e referências pessoais/locais (`human:augustosilva`) em arquivos rastreados, mantendo zero relação com qualquer empresa real.
- Endurecer `tests/test_privacy_sanitization.py` em TDD (RED → GREEN) para impedir regressão de licença ou vazamento de IDs reais/dados sigilosos.
- Preservar intactos os dados de validação (`validated_at`, `ok`, `comparisons`, `discrepancies`) de `docs/GENIE-PARITY-PROOF.json` enquanto redige apenas os IDs técnicos de telemetria (`conversation_id`, `message_id`, `statement_id`).
