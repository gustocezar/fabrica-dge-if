---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-024 Perfis de Compliance Autônomos (standard -> no-hooks -> zero-trace) com Alternância Reversível
description: Implement autonomous compliance profile detection starting from Profile 1 (standard) and auto-adapting to no-hooks or zero-trace based on host/cloud/DLP signals, with lossless reversible hook toggling, evidence stdout redaction, Portal status badge, and v5.6.2 docs/decks sync.
tags: [intentwise, delivery, compliance, hooks, privacy, zero-trace, v5.6.2]
timestamp: 2027-01-01T18:24:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Permitir que a fábrica opere com e sem hooks e rastro em arquivo de forma **autônoma e segura**, começando sempre no **Perfil 1 (`standard`)** e adaptando automaticamente para **`no-hooks`** ou **`zero-trace`** conforme o ambiente (Windows restrito, Databricks Apps cloud, política DLP/PII ou filesystem read-only), sem risco de perda de arquivos nem vazamento de dados.

## Outcome

- Motor determinístico `src/databricks_factory/governance/compliance_profile.py` + CLI `scripts/configure-compliance-mode.py`.
- Alternância reversível `.github/hooks` ↔ `.github/hooks.disabled` com 0 perda de arquivos e sanitização de evidências (`sanitize_evidence_payload`) no modo `zero-trace`.
- Exposição do perfil autônomo em `apps/factory_portal/server/index.mjs` (`/api/portal/status`) e `apps/factory_portal/public/index.html`, além de documentação atualizada (`README.md`, `docs/USER-PLAYBOOK.md`, `scripts/setup-windows.ps1`, `docs/spec/factory-blueprint.yaml`, `docs/architecture/`).

## Target Experience

```text
Host local, CI ou Databricks Apps
  -> detect_compliance_profile inicia no Perfil 1 (standard)
  -> Avalia sinais do ambiente (Windows restrito, Databricks Apps, DLP/PII, read-only)
  -> Seleciona autonomamente standard, no-hooks ou zero-trace
  -> Arquiva hooks em .github/hooks.disabled reversivelmente e sanitiza rastros em zero-trace
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Ambiente padrão (dev macOS/Linux com shell e escrita) | Mantém Perfil 1 (`standard`: skills + hooks + rastro) | Provado em `tests/test_compliance_profiles_autonomous.py` |
| Ambiente com shell restrito (Windows sem bash / `ConstrainedLanguage` / `databricks-apps` / `FACTORY_ALLOW_HOOKS=0`) | Adapta autonomamente para `no-hooks` e move `.github/hooks` para `.github/hooks.disabled` reversivelmente | Provado em `tests/test_compliance_profiles_autonomous.py` |
| Ambiente DLP / `FACTORY_ALLOW_FILE_TRACE=0` / `FACTORY_PII_STRICT=1` / read-only | Adapta autonomamente para `zero-trace` e sanitiza `stdout` de evidências (só hash + contadores + `exit_code`) | Provado em `tests/test_compliance_profiles_autonomous.py` |

## Experience Rules

- Ponto de partida padrão obrigatório: Perfil 1 (`standard`).
- Nunca deletar arquivos de hook — sempre mover reversivelmente entre `.github/hooks` e `.github/hooks.disabled`.
- Fail-closed para nomes de perfil inválidos (`ValueError` / exit code `2`).
- Escopo explícito protegido: `src/databricks_factory/governance/`, `scripts/configure-compliance-mode.py`, `scripts/setup-windows.ps1`, `apps/factory_portal/`, `docs/`, `README.md`, `tests/`.

## Success Scenario

Todos os testes TDD novos e existentes passam (`pytest` + `ruff` + `validate-dge-evidences.py` + `validate-factory-flow-gate.py`), PR #20 passa CI `2/2` GREEN nos dois repositórios, `v5.6.2` publicada e Portal atualizado em `dev`.

## Consequential Decisions

### D001 — Arquivamento Reversível em `.github/hooks.disabled` e Redação SHA-256 em `zero-trace`

Choice: Desativar hooks movendo `.github/hooks` para `.github/hooks.disabled` (nunca `rm -rf`) e no modo `zero-trace` substituir `stdout`/`stderr` brutos por resumo `{command, exit_code, passed_count, failed_count, stdout_sha256, redacted: true}`.

Rationale: Elimina risco de perda definitiva de arquivos ao alternar perfis e impede vazamento de PII/segredos em arquivos de rastro em ambientes corporativos restritos.

Evidence basis: user-request

Sources: `docs/raw_notes/DEM-024-autonomous-compliance-profiles.md`.

Applicability: `src/databricks_factory/governance/`, `scripts/configure-compliance-mode.py`, `apps/factory_portal/`.

## Constraints

- Não alterar `docs/GENIE-PARITY-PROOF.json` nem tags históricas (`v5.0.0`..`v5.6.1`).

## Delivery Strategy Expectations

- TDD `RED → GREEN`, governança nos dois repos, PR #20 CI `2/2` GREEN, release `v5.6.2` e redeploy em `dev`.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: CONTINUE

## Agent Autonomy

- **Permitido:** implementar, validar em TDD/CI, abrir PR #20, fazer merge após CI verde, publicar `v5.6.2` e reimplantar `fabrica-dge-portal-dev` em `dev`.
- **Bloqueado:** alterar `hml`/`prod` ou `docs/GENIE-PARITY-PROOF.json`.

## Maintainability Expectations

- Paridade exata de código, testes e docs entre `fabrica-dge-if`, `fabrica-edd-converge` e `../apresentacoes/`.

## Acceptance Criteria

### AC01 — Detecção Autônoma Começando no Perfil 1 (`standard`) com Fallback para `no-hooks` e `zero-trace`

Expected: `detect_compliance_profile` inicia em `standard`, adapta autonomamente conforme sinais do host/nuvem/DLP e rejeita perfis inválidos em fail-closed.

Sources: `docs/raw_notes/DEM-024-autonomous-compliance-profiles.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_compliance_profiles_autonomous.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_compliance_profiles_autonomous.py tests/test_docs_version_consistency.py` — passed (recorded in NODE-072 EVD-001).

### AC02 — Alternância Reversível sem Perda de Arquivos e Sanitização Zero-Trace

Expected: `--apply` alterna `.github/hooks` ↔ `.github/hooks.disabled` preservando 100% dos arquivos byte-a-byte na restauração, e `sanitize_evidence_payload` remove PII/tokens/caminhos brutos preservando `stdout_sha256` e contadores.

Sources: `docs/raw_notes/DEM-024-autonomous-compliance-profiles.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_compliance_profiles_autonomous.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_compliance_profiles_autonomous.py` — verified lossless archive/restore round-trip and redaction of PII/tokens/paths.

### AC03 — Integração no Portal Unificado, Documentação e Sync `v5.6.2`

Expected: `/api/portal/status` e sidebar exibem `complianceProfile` autônomo; `README.md`, `USER-PLAYBOOK.md`, `setup-windows.ps1`, `factory-blueprint.yaml` e decks sincronizados na `v5.6.2`.

Sources: `docs/raw_notes/DEM-024-autonomous-compliance-profiles.md`.

Required evidence: L2

Observed evidence: L2

Result: PASS

Planned verification: `tests/test_compliance_profiles_autonomous.py` + `tests/test_docs_version_consistency.py`.

Evidence: Executed `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_compliance_profiles_autonomous.py tests/test_docs_version_consistency.py tests/test_v550_release_maturity.py` — 38/38 passed cleanly.

## Actual Change Surface

- `src/databricks_factory/governance/__init__.py`
- `src/databricks_factory/governance/compliance_profile.py`
- `scripts/configure-compliance-mode.py`
- `scripts/setup-windows.ps1`
- `apps/factory_portal/server/index.mjs`
- `apps/factory_portal/public/index.html`
- `README.md`, `docs/USER-PLAYBOOK.md`, `docs/spec/factory-blueprint.yaml`, `docs/architecture/`
- `tests/test_compliance_profiles_autonomous.py`, `tests/test_v550_release_maturity.py`

## Delivery Retrospective

### Implementation Summary

Implementado motor autônomo de perfis de compliance (`standard` → `no-hooks` → `zero-trace`), CLI reversível `configure-compliance-mode.py`, exposição do perfil ativo no Portal Unificado (`/api/portal/status` + sidebar) e atualização documental/visual `v5.6.2` em ambos os repositórios e `../apresentacoes/`.

### How It Works

O motor começa sempre no Perfil 1 (`standard`) e rebaixa autonomamente para `no-hooks` (Windows sem shell POSIX, `ConstrainedLanguage`, Databricks Apps cloud ou `FACTORY_ALLOW_HOOKS=0`) ou `zero-trace` (`FACTORY_ALLOW_FILE_TRACE=0`, `FACTORY_PII_STRICT=1`, `CORPORATE_DLP_MODE=1`, `FACTORY_EPHEMERAL_TRACE=1` ou filesystem read-only). Desativar hooks move `.github/hooks` para `.github/hooks.disabled` de forma 100% reversível.

### Autonomous Decisions

Adicionado link direto para `Central de Apresentações` na barra lateral do Portal ao lado do novo badge de Compliance para melhorar descoberta imediata.

### Drawbacks and Residual Risks

A detecção autônoma de políticas corporativas de DLP depende de variáveis de ambiente padronizadas (`CORPORATE_DLP_MODE`, `FACTORY_PII_STRICT`, `FACTORY_ALLOW_FILE_TRACE`) ou permissão real de escrita; administradores corporativos podem fixar `FACTORY_COMPLIANCE_PROFILE=zero-trace` via política de ambiente.

### Verification Summary

38/38 testes focados (15 novos em TDD + consistência documental, privacidade e maturidade) e `ruff check` verdes em ambos os repositórios.

## Knowledge Promotion

- Usar `scripts/configure-compliance-mode.py --mode auto --apply` em onboarding de novas estações Windows ou pipelines corporativos restritos.
