# DEM-010 — Renovação da Prova Ao Vivo Genie, Validação Ao Vivo hml/prod, Aceite EDD e Preparação Tag v5.3.1 + Limpeza de Histórico Git

**Solicitação explícita do usuário (2026-12-31 — "continue com todos"):**
1. Renovar a prova ao vivo da Databricks Genie (`docs/GENIE-PARITY-PROOF.json` / `.md`) com redação automática de IDs técnicos (`<REDACTED_CONVERSATION_ID>`, `<REDACTED_MESSAGE_ID>`, `<REDACTED_STATEMENT_ID>`).
2. Executar e validar `hml` e `prod` ao vivo no Databricks (`dbx-workshop`) via DABs (passando `warehouse_id` e `alert_email` somente via env em runtime, sem gravar no Git) e registrar evidência factual em `docs/RELEASE-v5.0-AUDIT.md`.
3. No `fabrica-edd-converge`, executar o aceite autorizado pelo proprietário (`./bin/taskspec accept --stamp`) nas Task-Specs pendentes, registrar transparentemente o contexto single-maintainer e atualizar `tests/test_r5_b3_edd_release_acceptance_guard.py` + `docs/EDD-PENDING-ACCEPTANCE-REVIEW.md` para `check-edd-release-readiness.py` = `ok: true`.
4. Atualizar `tests/test_r5_a1_v531_and_v530_known_issue.py` para validar o invariante comportamental das tags históricas (`v5.2.0` ancestral de `v5.3.0`; `v5.3.0` ainda contém código pré-hotfix sem `FROM VALUES`) de forma compatível com a reescrita de histórico `git filter-repo` autorizada pelo usuário.
5. Cortar a tag `v5.3.1` e executar limpeza de histórico Git (`git filter-repo` + `force-push`) para remover dados antigos de commits pré-Rodada 1 dos repositórios (especialmente `fabrica-dge-if` que está público).
