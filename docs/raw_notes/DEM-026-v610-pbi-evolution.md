# DEM-026 — Evolução `v6.1.0`: Mapeador Assistido Power Query M → Unity Catalog, Data Binder (`dados.json` → HTML/React) & Planejador Assistido de DAX Complexo

- **Solicitante:** Owner / Mantenedor (autorização explícita em 2027-01-01)
- **Versão alvo:** `v6.1.0` nos dois repositórios (`fabrica-dge-if` e `fabrica-edd-converge`)
- **Escopo autorizado:**
  1. **Mapeador Assistido M → Unity Catalog (`src/databricks_factory/powerbi/powerquery_uc_mapper.py`):** extrai origens `Databricks.Catalogs(...)`, `Sql.Database(...)`, `Value.NativeQuery(...)` e fontes externas (`SharePoint`/`Excel`/`Csv`/`Table.FromRows`) do `DataMashup`, gerando `uc_source_suggestions.json` com `status: "suggested_awaiting_confirmation"` (nunca auto-confirmado).
  2. **Data Binder Validado (`src/databricks_factory/powerbi/data_binder.py` + `scripts/pbi-bind-data.py`):** vincula `dados.json` (ou `checkpoint.json` + `results/*.json` do `dbx-sql-executor.py`) diretamente aos templates HTML (`bound_dashboard.html` com seletor de 4 estilos visuais + filtros reais + bloqueio multimoneda) e React (`BoundDashboardData.ts`), bloqueando truncamento (`truncated: true`), falhas e valores não finitos (`NaN`/`Infinity`) sem jamais mascarar erro com `0,00`.
  3. **Planejador Assistido de DAX Complexo (`src/databricks_factory/powerbi/dax_assisted_planner.py`):** preserva o status `pending` das medidas bloqueadas (zero aproximação silenciosa), mas gera `dax_assisted_plans.json` com SQL revisável para aprovação humana (`bridge` M:N, CTE 2 etapas para `SUMX` linha a linha e `DENSE_RANK` + `WHERE rnk <= N` para `RANKX`/`Top N`), com teste PySpark local para o CTE gerado.
  4. **Integração no Orquestrador (`scripts/pbi-migration-orchestrator.py`), Suíte TDD (`tests/test_v610_pbi_evolution.py`) e Sincronia `v6.1.0`** em blueprint, docs, Portal, decks `00`–`06` e `../apresentacoes/`.

- **Restrições invioláveis:**
  - Nunca auto-confirmar origens nem alterar `pending` para `translated` sem aprovação humana;
  - Nunca editar `docs/GENIE-PARITY-PROOF.json` nem tags históricas (`v5.0.0`..`v6.0.0`).
