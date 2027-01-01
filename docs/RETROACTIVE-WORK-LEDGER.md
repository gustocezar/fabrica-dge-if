# Registro Retroativo de Trabalho — Rodadas 1 a 3 (`v5.0.0` – `v5.2.0`)

> **Transparência obrigatória (Item B1 — Rodada 4):** este registro é **estritamente retroativo**. As correções das Rodadas 1, 2 e 3 foram executadas diretamente em código/testes **sem abertura prévia de demanda/contrato no `delivery-graph/` (DGE-IF) ou Task-Specs pré-código em `tasks/` (EDD)**, e **sem simulação de aprovação prévia**.

## Escopo coberto retroativamente

| Rodada / Release | Escopo Técnico Executado | Governança Real na Época | Status de Auditoria |
| --- | --- | --- | --- |
| **Rodada 1 (`v5.0.0`)** | Itens 1–16 (YTD dinâmico, paridade DAX/UC real, expiração 7d Genie, Gitleaks, HTTP 503, Auto CDC + quarentena, DQ tables, parametrização targets, FinOps tags, privacidade) | Executado sem abertura de `DEM-*` no DGE-IF e sem `Task-Spec` pré-código no EDD | Auditado em Rodada 2 (`CONSERTOS-GEMINI-RODADA-2.md`) |
| **Rodada 2 (`v5.1.0`)** | Hardening PySpark real, FX BCB PTAX, RBAC SCIM server-side, SQL renderizado por target, billing tags, evidências DGE `EVD-003` em `NODE-006`/`NODE-007` | 1 Task-Spec retroativa no EDD (`T-20261226-orders-sdp-auto-cdc-quarantine.md`, criada após o código e aceita pela mesma identidade — **não** é aceite independente) | Auditado em Rodada 3 (`CONSERTOS-GEMINI-RODADA-3.md`) |
| **Rodada 3 (`v5.2.0`)** | FX histórico 730d, MXN fail-closed, lista de moedas, `NaN`/`Infinity`, PII allowlist Silver+Quarentena, contrato completo no DQ Gate, UTC `updated_at`, Power BI `HASONEVALUE`, Genie drift CI, build no deploy, `bundle validate dev/hml/prod`, alinhamento de docs (tag `v5.2.0`: `e5edd9b` DGE-IF / `54acdb3` EDD pós-reescrita 31/12) | 22 commits no DGE-IF e 34 commits no EDD sem abertura de nova `DEM-*` ou `Task-Spec` pré-código; **no EDD, os 9 passes do Converge (`cvg/`) e a barreira adversarial (`THE BARRIER`) NÃO foram executados** | Auditado em Rodada 4 (`CONSERTOS-GEMINI-RODADA-4.md`) |

## A partir da Rodada 4 (Fluxo Nativo Obrigatório)

- **Parte A (`A1`–`A7`):** registrada **antes do código** em `DEM-003` + `IW-003` (DGE-IF) e em 6 Task-Specs pré-código seladas `TIER=1` com `accepted: false` reservado a identidade independente (EDD).
- **Parte B (`B1`–`B6`):** registrada **antes do código** em `DEM-005` + `IW-004` (DGE-IF) e em Task-Specs pré-código seladas `TIER=1` com `accepted: false` (EDD), além de protegida por gate de CI (`scripts/validate-factory-flow-gate.py`) e auditor de evidências (`scripts/validate-dge-evidences.py`).
