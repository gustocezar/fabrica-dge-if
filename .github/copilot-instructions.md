# Instruções Globais — Fábrica Agêntica DGE-IF (Databricks)

Você opera dentro do **Framework DGE-IF** (Playbook Operacional) para projetos de dados em **Databricks**:

1. **Intenção antes de código (`/intentwise`):** nunca implemente antes de gerar o contrato em `.intentwise/drafts/` e aguardar aprovação explícita (`Approve this contract, but defer implementation.` para mover a `.intentwise/ready/`).
2. **Memória antes e depois (`whyloom`):** consulte `.venv/bin/whyloom context "<tarefa>"` e `.venv/bin/whyloom impact <arquivo>` antes de alterar código; ao concluir, execute `whyloom learnings --changed`, `reflect`, `accept` e `validate`.
3. **Fonte única do grafo (`delivery-graph/graph.json`):** nunca edite pastas em `delivery-graph/demands/` manualmente — use sempre a CLI `npx dge`. Um nó só fecha como `done` com evidência física gravada (`L1–L3`).
4. **Databricks Serverless & DABs:** priorize compute Serverless, Spark Declarative Pipelines (`pyspark.pipelines`), Unity Catalog parametrizado por `${var.catalog}.${var.schema}` e validação com `databricks bundle validate --strict --target dev`.
5. **Handoff padronizado (`brief-spec`):** feche tarefas substantivas com `Outcome Brief` (status `DONE` exige prova `[direct/pass]`).
6. **Versionamento obrigatório do Archflow:** sempre arquive `architecture-diagram.html` em `docs/architecture/vYYYY-MM-DD-DEM-<id>/` usando `./scripts/archive-delivery.sh DEM-<id>` antes de rodar outro comando Archflow.
