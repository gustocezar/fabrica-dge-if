# DEM-005 — Rodada 4 (Parte B): Fluxo da Intenção à Entrega, Gates de Fluxo, Evidências, Status Semanal, Portal Cloud & Apresentações

- **Origem:** Auditoria externa `CONSERTOS-GEMINI-RODADA-4.md` — Parte B (`B1`–`B6`)
- **Restrições:** Branch `fix/rodada-4-parte-a`, TDD (RED → GREEN), zero `push`/`merge`/`tag`/`deploy`/Databricks sem autorização explícita, `docs/GENIE-PARITY-PROOF.json` intocado.

## Itens (B1–B6)

1. **B1 — Registro retroativo honesto das rodadas anteriores:** registrar Rodadas 1–3 (`v5.0.0`–`v5.2.0`) como **retroativas** sem simular aprovação prévia (e explicitar no EDD que os 9 passes/barreira adversarial do Converge não foram executados naqueles commits).
2. **B2 — Gate de fluxo no CI (`scripts/validate-factory-flow-gate.py`):** reprovar mudanças em `src/`, `resources/`, `apps/` ou `ontology/` sem ID de demanda/contrato aprovado (DGE-IF) ou Task-Spec validada e selada (EDD), prevendo exceção explícita com justificativa (`FLOW-WAIVER:`); no EDD, validar todas as Task-Specs em `tasks/` no CI.
3. **B3 — Auditor de evidências DGE (`scripts/validate-dge-evidences.py`):** reprovar provas vazias (`echo ok` satisfazendo `pytest -v`), conferindo se o comando gravado corresponde à validação exigida pelo nó e reexecutando no CI.
4. **B4 — Status semanal real (`scripts/generate-weekly-status.py`):** ler `tasks/_state.yaml` no EDD (eliminando `0/0 nós, 0%`), calcular dinamicamente o próximo marco (sem texto fixo de `warehouse_id`/deploy em `dev`), reportar commits sem demanda/tarefa como pendência e atualizar os arquivos versionados em `docs/reports/weekly/`.
5. **B5 — Caminho do Portal no Databricks App:** varrer também `FACTORY_STATE_DIR/docs/raw_notes` no `intake-scan`, trocar `npx dge` por `npx --no-install dge`, expor `capabilities` para desabilitar com explicação ações locais indisponíveis na nuvem (retornando HTTP 501 se chamadas), e listar em `/api/factory/propose-pr` os arquivos realmente alterados pelo `git status`.
6. **B6 — Apresentações e versões consistentes:** sincronizar `/apresentacoes` a partir da versão atual, subir `spec_version` para `5.3.0` (sem mover a tag `v5.2.0`), distinguir claramente nos slides do EDD o que já foi executado vs. capacidade disponível (9 passes/Barreira), e só afirmar fechamento por prova física respaldado pelo gate B3.
