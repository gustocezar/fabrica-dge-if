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

## Fluxo A — Manipular Power BI 100% via Código (Sem MCP e Sem Abrir PBI Desktop)

### A1. Trabalhando diretamente em `.pbit` PBIR moderno (`scripts/pbi-pbit-studio.py`)
- **Inspecionar com anonimização total (0 vazamento de nomes):**
  ```bash
  .venv/bin/python scripts/pbi-pbit-studio.py inspect --input meu_dash.pbit --anonymize
  ```
- **Adicionar novo KPI DAX + `cardVisual` oficial PBIR (`2.15.0`) e limpar `SecurityBindings`:**
  ```bash
  .venv/bin/python scripts/pbi-pbit-studio.py add-kpi \
    --input meu_dash.pbit --output meu_dash_mod.pbit \
    --name "KPI_Novo" --expression "DIVIDE([Receita], [Pedidos], 0)" --format-string "R$ #,##0.00"
  ```
- **Converter `.pbit` → pasta PBIP oficial (TMDL + PBIR) pronta para Git / Power BI Web:**
  ```bash
  .venv/bin/python scripts/pbi-pbit-studio.py pbit-to-pbip --input meu_dash.pbit --output-dir bi/meu_projeto
  ```
- **Empacotar PBIP limpo para entrega Desktop (`.zip` sem `.abf`):**
  ```bash
  .venv/bin/python scripts/pbi-pbit-studio.py package-pbip --project-dir bi/meu_projeto --output dist/meu_projeto_pbip.zip
  ```

### A2. Trabalhando em PBIP versionado no Git (`scripts/pbi-add-measure.py` + `pbi-tmdl-gate.py`)

1. **Impacto & Contrato:**
   - Rode `.venv/bin/whyloom impact bi/<projeto>/...` para identificar tabelas Databricks e medidas DAX dependentes.
   - Feche o contrato no `/intentwise` (ou Pass 0–4 EDD) definindo fórmula, grão, formatação e critério de paridade.
2. **Autoria de Medida DAX + Visual PBIR `visual.json` (`2.15.0`) com auto-posicionamento:**
   - Delegue ao agente `powerbi-tmdl-specialist` ou use o utilitário determinístico:
     ```bash
     .venv/bin/python scripts/pbi-add-measure.py \
       --project-dir bi/orders_executive \
       --table-file gold_orders_daily.tmdl \
       --name "Discount Rate %" \
       --expression "DIVIDE([Gross Revenue] - [Net Revenue], [Gross Revenue], 0)" \
       --format-string "0.0%" \
       --page overview \
       --title "Taxa de Desconto %"
     ```
3. **Gate Obrigatório de Governança (`pbi-tmdl-gate.py`):**
   ```bash
   .venv/bin/python scripts/pbi-tmdl-gate.py --project-dir bi/orders_executive --strict
   ```
   Valida TMDL + `database.tmdl` + schema PBIR (`pages.json`, `page.json`, `visuals/*/visual.json`), bloqueia anti-patterns DAX e retorna o mapa completo **Medida → Visuais** (`measure_usage` + `unused_measures`).
4. **Publicação Governada:** abra PR → revisão no Git → entregue a pasta/ZIP PBIP para Power BI Desktop **ou** faça `git push` para **Power BI/Fabric Git Integration** (Web).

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
