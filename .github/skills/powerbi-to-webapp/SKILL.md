---
name: powerbi-to-webapp
description: Govern Power BI projects 100% as code (PBIP + TMDL + PBIR) without opening Power BI Desktop, or migrate existing Power BI dashboards into interactive HTML/React web apps backed by Databricks SQL and Unity Catalog Metric Views.
license: MIT
---

# Power BI-as-Code & Migração para HTML / React (Databricks)

Esta skill conecta os módulos do `copilot-collection` (`/powerbi-reverse-engineer`, `powerbi-tmdl-specialist` e `powerbi-modeling-mcp`) aos motores da Fábrica Agêntica (`Whyloom`, `Intentwise`, `Delivery Graph` / `Task-Spec`, `Databricks DABs` e `pbi-tmdl-gate.py`).

## Pré-requisito de Formato
- Projetos legados `.pbix` precisam ser convertidos **uma única vez** para **PBIP (TMDL + PBIR)** (via *Salvar Como PBIP* no Power BI Desktop, `pbi-tools` ou exportação via `powerbi-modeling-mcp`).
- Uma vez em PBIP no Git (ex.: `bi/<projeto>/`), **toda manutenção, criação de KPIs e auditoria ocorre 100% via código sem abrir o Power BI Desktop**.

## Fluxo A — Manipular Power BI 100% via Código (Adicionar Indicadores Governados)

1. **Impacto & Contrato:**
   - Rode `.venv/bin/whyloom impact bi/<projeto>/...` para identificar tabelas Databricks e medidas DAX dependentes.
   - Feche o contrato no `/intentwise` (ou Pass 0–4 EDD) definindo fórmula, grão, formatação e critério de paridade.
2. **Autoria de Medida DAX + Visual PBIR (sem abrir PBI Desktop):**
   - Delegue ao agente `powerbi-tmdl-specialist` ou use o utilitário determinístico:
     ```bash
     .venv/bin/python scripts/pbi-add-measure.py \
       --project-dir bi/orders_executive \
       --table-file gold_orders_daily.tmdl \
       --name "Discount Rate %" \
       --expression "DIVIDE([Gross Revenue] - [Net Revenue], [Gross Revenue], 0)" \
       --format-string "0.0%" \
       --page overview \
       --title "Taxa de Desconto %" \
       --card-format percent
     ```
3. **Gate Obrigatório de Governança (`pbi-tmdl-gate.py`):**
   ```bash
   .venv/bin/python scripts/pbi-tmdl-gate.py --project-dir bi/orders_executive --strict
   ```
   Bloqueia automaticamente: `/` direto sem `DIVIDE()`, `FORMAT()` em medida, `EARLIER()` em medida, `SUM([medida])`, ausência de `dataCategory: Time` com *Time Intelligence*, BOM UTF-8, EOL misto, segredos hardcoded e referências quebradas entre visuais PBIR (`page.json`) e o modelo TMDL.
4. **Publicação Governada:** abra PR → revisão no Git → promoção via **Power BI/Fabric Git Integration** ou **XMLA / Tabular Editor** (sempre com aprovação humana explícita).

## Fluxo B — Migrar Power BI Inteiro para HTML / React / Databricks App

1. **Engenharia Reversa Read-Only (Offline TMDL ou Live MCP):**
   - Execute os extratores de `/powerbi-reverse-engineer`:
     - `extract_query_registry.py <tmdl-dir>` (Power Query M, DirectQuery SQL, tabelas e colunas)
     - `extract_model_semantics.py <tmdl-dir>` (medidas DAX, relacionamentos e RLS)
   - Se conectar via `powerbi-modeling-mcp` (`.vscode/mcp.json` / `.mcp.json`), **nunca** use `--skipconfirmation` e sempre gere prova antes/depois com `readonly_evidence.py`.
2. **Gerar App HTML Interativo + Unity Catalog Metric View YAML:**
   ```bash
   .venv/bin/python scripts/pbi-to-html.py --repo-root . --project-dir bi/orders_executive
   ```
   Saídas geradas:
   - `docs/architecture/pbi-migrated-dashboard.html` — dashboard web interativo com filtros, cards KPI, gráficos e tabela auditável **DAX → Databricks SQL**.
   - `docs/architecture/pbi-databricks-metrics.yaml` — definição inicial de **Unity Catalog Metric View** pronta para Databricks SQL / Databricks Apps (AppKit React).
3. **Validação de Paridade Numérica (Gate de Migração):**
   - Compare totais e recortes por dimensão entre o Power BI original (`dax_query_operations` via `powerbi-modeling-mcp` ou export CSV) e a tabela/Metric View Databricks (`dq_runner.py` / SQL Warehouse).
   - Só considere a migração `DONE` quando a divergência numérica for `<= 0.01%` (ou tolerância aprovada no contrato).
