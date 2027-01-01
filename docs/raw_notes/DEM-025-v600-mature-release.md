# DEM-025 — Fechamento da Versão Madura `v6.0.0` (Provas Ao Vivo, Documentação Completa, Spec & Governança Dual)

- **Solicitante:** Owner / Mantenedor (autorização explícita em 2027-01-01)
- **Versão alvo:** `v6.0.0` nos dois repositórios (`fabrica-dge-if` e `fabrica-edd-converge`)
- **Escopo autorizado:**
  1. Executar e registrar evidências ao vivo no Databricks `dev` (`dbx-workshop`): paginação real multi-chunk do `dbx_sql_executor.py` em SQL Warehouse e execução de lote recente em `dev` para comprovar DQ Gate `17/17` (`freshness_within_sla_24h: true`), além de QA visual ao vivo no navegador do Portal Unificado + Central de Apresentações (`00` e `06` Slide 6) + Orders BI App.
  2. Consolidar toda a documentação operacional e de auditoria para `v6.0.0`:
     - `docs/RELEASE-v5.0-AUDIT.md` (fechamentos factuais de `v5.6.0`, `v5.6.1`, `v5.6.2` e `v6.0.0` + tabela de mapeamento pós-reescrita);
     - `docs/USER-PLAYBOOK.md` (6 Modelos de Instalação + Central `00` e Deck `06` na Seção 6);
     - `docs/OPERATIONAL_RUNBOOK.md` (atualização de `v1.8.0` → `v6.0.0` com Portal Dual, Compliance Autônomo e 6 Modelos de Instalação);
     - `docs/spec/factory-blueprint.yaml` (`spec_version: "6.0.0"` + registro dos novos scripts `configure_compliance_mode`, `pbi_migration_orchestrator`, `dbx_sql_executor`, `pbi_preview_server`);
     - `docs/reports/weekly/` regenerado via `generate-weekly-status.py` nos dois repositórios;
     - `README.md`, `apps/factory_portal/{public/index.html,server/index.mjs}`, `scripts/setup-windows.ps1`, decks `docs/architecture/00`–`06` e espelho `../apresentacoes/`.
  3. Adicionar suíte TDD `tests/test_v600_mature_release.py` validando a integridade completa da `v6.0.0` (spec, audit, playbook, runbook, 6 modelos de instalação, perfis de compliance, decks UTF-8 sincronizados e preservação de `docs/GENIE-PARITY-PROOF.json` e tags históricas).
  4. Abrir PRs nos dois repositórios, confirmar CI `2/2` GREEN, fazer merge, publicar releases `v6.0.0` e reimplantar `fabrica-dge-portal-dev` em `dev`.

- **Fora de escopo (declarar honestamente como `não verificado`):**
  - Deploy/execução ao vivo em `hml` e `prod` (permanecem validados via `databricks bundle validate --strict`);
  - Execução E2E dos 9 passes do Converge `cvg/` / `THE BARRIER` no EDD;
  - Alteração de `docs/GENIE-PARITY-PROOF.json` ou de tags históricas (`v5.0.0`..`v5.6.2`).
