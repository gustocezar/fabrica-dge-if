---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
title: DEM-012 Bloco 1 (P0) — Proveniência SHA-256, Contexto Estruturado/Bookmarks, Executor SQL Resiliente Windows e Preflight Git
description: Implement Block 1 (P0) hardening for real-world multi-table Power BI migrations on Windows: SHA-256 source provenance manifests, structured filter/bookmark/group extraction, Windows-safe resumable Databricks SQL batch executor, and Git-root/environment preflight guard.
tags: [intentwise, delivery, powerbi, provenance, bookmarks, databricks, windows, preflight]
timestamp: 2026-12-31T17:35:00Z
---

# Intentwise Delivery Contract

Status: APPROVED

## Intent

Endurecer o núcleo de extração Power BI, execução Databricks SQL e preflight operacional da fábrica para eliminar bloqueios P0 observados em migrações corporativas reais (mistura de revisões de PBIT, datas inferidas por regex cego, bookmarks convertidos em páginas, `WinError 206`, `UnicodeDecodeError` CP1252, lotes não retomáveis, truncamento > 50k linhas e raiz Git ampla).

## Outcome

Quatro capacidades P0 entregues em módulos Python puros e integradas às CLIs da fábrica com cobertura TDD completa sobre fixtures sintéticas multi-tabela, mantendo 100% de compatibilidade retroativa com os gates e testes existentes.

## Target Experience

```text
docs/raw_notes/DEM-012-p0-pbi-provenance-context-executor-preflight.md
  -> .intentwise/ready/IW-011-p0-pbi-provenance-context-executor-preflight.md (APPROVED)
  -> delivery-graph DEM-012 (REQ-036..039, NODE-033..036)
  -> TDD RED -> GREEN em P0.1, P0.2, P0.3, P0.4 -> PR #9 CI 2/2 GREEN
```

## Interaction States

| Trigger or state | Observable result | Persistent meaning or evidence |
| --- | --- | --- |
| Dois `.pbit` de revisões diferentes comparados/combinados (P0.1) | `build_source_manifest` calcula SHA-256 + relações exatas (`active`/`inactive`/`bothDirections`/`manyToMany`); `verify_source_compatibility` bloqueia com `SOURCE_MISMATCH` | Provado em `tests/test_p0_1_source_provenance.py` |
| Layout com filtros conflitantes, JSON corrompido, bookmarks, grupos aninhados e `isHidden` (P0.2) | `extract_structured_filter_context` registra `filters_by_scope`, `has_conflicts`, `parse_errors` e `effective_context_proven=False`; bookmarks ficam em `bookmarks[]`, nunca em `pages[]` | Provado em `tests/test_p0_2_structured_filter_and_bookmarks.py` |
| Lote SQL longo (> 32 KB) com acentos UTF-8, falha parcial no meio e resultado > 50k linhas (P0.3) | `ResumableBatchExecutor` envia via stdin + UTF-8, persiste checkpoint por query, retoma sem repetir `succeeded`, marca `truncated` > 50k linhas e bloqueia alvo inválido ou start automático de warehouse | Provado em `tests/test_p0_3_dbx_sql_executor_resilient.py` |
| Projeto aberto dentro de raiz Git igual ao diretório home (P0.4) | `scripts/preflight-check.py` reprova com `UNSAFE_GIT_ROOT` e separa pré-requisitos ausentes de erro de código | Provado em `tests/test_p0_4_preflight_git_root_guard.py` |

## Experience Rules

- Nunca gravar dados, nomes de relatórios, tabelas ou caminhos de empresas reais nos repositórios (100% fixtures sintéticas).
- Nunca publicar ou alterar relatórios no Power BI.
- Todo commit carrega o ID completo `DEM-012`.

## Success Scenario

Todos os 4 módulos (`P0.1`–`P0.4`) provados em TDD RED → GREEN, `NODE-033..036` concluídos com evidências físicas reexecutáveis no CI e GitHub Actions 2/2 verde nos dois repositórios.

## Consequential Decisions

### D001 — Módulo dedicado `src/databricks_factory/powerbi/` para proveniência, contexto e executor SQL

Choice: Isolar as novas engines P0 em `src/databricks_factory/powerbi/` (`provenance.py`, `layout_context.py`, `dbx_sql_executor.py`) e integrá-las em `scripts/pbi-universal-engine.py`, `scripts/genie-parity-validator.py`, `scripts/dbx-sql-executor.py` e `scripts/preflight-check.py`.

Rationale: Mantém o código importável, testável em unidade sem acoplamento de CLI e fácil de evoluir nos Blocos 2 e 3.

Evidence basis: repository

Sources: `docs/raw_notes/DEM-012-p0-pbi-provenance-context-executor-preflight.md`.

Applicability: `src/databricks_factory/powerbi/`, `scripts/`, `tests/`.

## Constraints

- Preservar compatibilidade retroativa com as chaves existentes de `extract_universal_to_tmdl` e `genie-parity-validator.py`.
- Zero dados pessoais/corporativos; `test_privacy_sanitization.py` verde.

## Delivery Strategy Expectations

- Um bloco atômico de testes e implementação por item (`P0.1`–`P0.4`), evidências físicas `NODE-033..036` e PR #9 validado no CI.

## Learning Mode

Mode: COMPLETION

## Execution

Disposition: DEFERRED

## Agent Autonomy

- **Permitido:** implementar P0.1–P0.4 em TDD, integrar nos scripts, gravar evidências DGE/EDD, abrir PR #9 e mesclar após CI 2/2 verde.
- **Bloqueado:** incluir nomes/dados reais de clientes ou publicar no Power BI.

## Maintainability Expectations

- Paridade exata de `src/databricks_factory/powerbi/`, `scripts/` e `tests/test_p0_*.py` entre `fabrica-dge-if` e `fabrica-edd-converge`.

## Acceptance Criteria

### AC01 — Proveniência SHA-256 e bloqueio de mistura de fontes (P0.1)

Expected: `build_source_manifest` e `verify_source_compatibility` operam em streaming e bloqueiam mistura de fontes; `extract_universal_to_tmdl` emite `source_manifest`.

Sources: `docs/raw_notes/DEM-012-p0-pbi-provenance-context-executor-preflight.md`.

Required evidence: L2

Planned verification: `tests/test_p0_1_source_provenance.py`.

Observed evidence: NONE

Evidence: Pending NODE-033 execution.

Result: UNPROVEN

### AC02 — Contexto estruturado de filtros, bookmarks separados e grupos resolvidos (P0.2)

Expected: Filtros extraídos por escopo sem engolir erros, conflitos sinalizados, bookmarks separados de páginas, coordenadas absolutas de grupos e campos de referência capturados.

Sources: `docs/raw_notes/DEM-012-p0-pbi-provenance-context-executor-preflight.md`.

Required evidence: L2

Planned verification: `tests/test_p0_2_structured_filter_and_bookmarks.py`.

Observed evidence: NONE

Evidence: Pending NODE-034 execution.

Result: UNPROVEN

### AC03 — Executor SQL Databricks Windows-safe e retomável (P0.3)

Expected: Transporte via stdin, UTF-8 estrito, validação de alvo, bloqueio de start automático de warehouse, checkpoint atômico retomável por consulta e marcação explícita de truncamento > 50k linhas.

Sources: `docs/raw_notes/DEM-012-p0-pbi-provenance-context-executor-preflight.md`.

Required evidence: L2

Planned verification: `tests/test_p0_3_dbx_sql_executor_resilient.py`.

Observed evidence: NONE

Evidence: Pending NODE-035 execution.

Result: UNPROVEN

### AC04 — Preflight operacional com trava de raiz Git ampla (P0.4)

Expected: `scripts/preflight-check.py` detecta `UNSAFE_GIT_ROOT`, separa pré-requisito de erro de código e suporta `--offline`.

Sources: `docs/raw_notes/DEM-012-p0-pbi-provenance-context-executor-preflight.md`.

Required evidence: L2

Planned verification: `tests/test_p0_4_preflight_git_root_guard.py`.

Observed evidence: NONE

Evidence: Pending NODE-036 execution.

Result: UNPROVEN
