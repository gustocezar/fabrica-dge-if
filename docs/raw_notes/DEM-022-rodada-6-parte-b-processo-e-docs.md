# DEM-022 — Rodada 6 (Parte B): Processo, Governança, Evidências e Documentação (`B1`–`B5`)

- **Fonte:** `CONSERTOS-GEMINI-RODADA-6.md` (Parte B, itens `B1`–`B5`), autorizado pelo usuário após conclusão da Parte A (`DEM-021`).
- **Base:** branch `fix/rodada-6-parte-a-precisao-dados-bi` (sobre `v5.5.1`).
- **Regras:** branch local sem push/merge/tag/deploy; sem `taskspec accept`; TDD (`RED → GREEN`) em cada item; zero recursos novos; marcar o não executado como "não verificado".

## Escopo (B1–B5)

- **B1 — Modelo honesto de aceite no EDD + validação de commit existente + gate no CI:** adotar Opção 1 (mantenedor único: substituir "aceite independente" por "autoaceite autorizado" em docs/slides), exigir em `scripts/check-edd-release-readiness.py` que o aceite só cite commit existente no Git e não anteceda o selo/commit, e integrar a verificação no CI (`.github/workflows/ci-edd.yml` e `azure-pipelines.yml`).
- **B2 — Alinhamento de documentos, slides e status semanal:** definir regra de transição `accepted: true` → `done` no gerador de status semanal (`scripts/generate-weekly-status.py`), corrigir leitura de `validated_at` na prova da Genie, regenerar relatórios semanais e alinhar decks `02`/`04`/`05` + `../apresentacoes/` + `tests/test_r4_b6_presentations_and_versioning.py`.
- **B3 — Proteção de `tests/`, `delivery-graph/` e `.intentwise/` no Flow Gate:** `scripts/validate-factory-flow-gate.py` passa a proteger `tests/`, `delivery-graph/` e `.intentwise/`, e detecta remoção/enfraquecimento de asserções em `tests/` exigindo demanda aberta ou Task-Spec selada.
- **B4 — Hardening do validador de evidências DGE:** `scripts/validate-dge-evidences.py` exige executável exato (recusando `ls pytest ...`), recusa flags que impedem execução ou reduzem testes (`--collect-only`, `--co`, `--version`, `-k`, `--deselect`, `--help`) e exige ao menos 1 teste aprovado na saída capturada/reexecutada.
- **B5 — Referências quebradas após reescrita do histórico (31/12/2026):** criar tabela "código antigo → código atual / tag" e atualizar citações quebradas em `docs/RELEASE-v5.0-AUDIT.md` e `docs/RETROACTIVE-WORK-LEDGER.md`, registrar a reescrita de histórico e avisar que clones antigos precisam ser refeitos.
