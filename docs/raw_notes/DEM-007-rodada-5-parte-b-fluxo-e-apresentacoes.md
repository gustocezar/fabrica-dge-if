# DEM-007 — Rodada 5 Parte B: Fluxo, Gates CI, Evidências, Portal Cloud & Apresentações (Objetivos, Intenção e Ganho)

**Origem:** Auditoria externa `/Users/augustosilva/fabrica_agentica_edd/CONSERTOS-GEMINI-RODADA-5.md` (Parte B: `B1`–`B6`) + solicitação explícita do usuário para adicionar objetivos, intenção e proposta de valor (ganho) de cada módulo/passo nas apresentações e atualizar o Git.

## Escopo Aprovado
- **B1 (`validate-factory-flow-gate.py`):** exigir demanda aberta no início do PR + cobertura de arquivos, verificar cada commit individualmente, falhar fechado quando `git diff` falhar, proteger também `scripts/`, `databricks.yml`, `.github/`, `bi/`, verificar HMAC real no EDD e substituir `FLOW-WAIVER:` solto por arquivo estruturado (`reason`, `owner`, `files`, `expires_on`).
- **B2 (`ci-edd.yml`):** exigir `TASKSPEC_SIGNING_KEY` e Tier 1 HMAC no CI do EDD (sem fallback para Tier 2 warning).
- **B3 (`EDD` aceite independente):** gerar pacote de revisão `docs/EDD-PENDING-ACCEPTANCE-REVIEW.md` (sem auto-aceite) e gate `scripts/check-edd-release-readiness.py` bloqueando nova tag enquanto houver tarefa crítica sem aceite.
- **B4 (`validate-dge-evidences.py` + `ci-dge-if.yml`):** impedir bypass via `python3 -c 'print("pytest ...")'` comparando invocação real (não substring) e reexecutar automaticamente todas as demandas não legadas no CI.
- **B5 (`intake-inventory.py` + `apps/factory_portal/server/index.mjs`):** gravar/ler `.intake-inventory.json` em `STATE_DIR` para sobreviver a novos deploys.
- **B6 (Apresentações honestas + Objetivos, Intenção e Ganho de Negócio):** corrigir exageros no Deck 05 e contagem antiga (`5 testes`) no Deck 02, adicionar objetivo, intenção e ganho de negócio por módulo/passo nos Decks 05 e 04 e sincronizar `../apresentacoes/`.
