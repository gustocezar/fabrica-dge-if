# Runbook Oficial — Copilot CLI para Migração Power BI → Databricks & React (`v5.4.0+`)

Este guia operacional foi desenhado para uso direto com o **GitHub Copilot CLI** (ou VS Code Copilot) em estações Windows corporativas e Linux/macOS, garantindo fluxo governado, zero falsos positivos de homologação e visualizações dinâmicas em React (**Apache ECharts + TanStack Table**).

---

## Regras Invioláveis (Ler Antes de Executar)

1. **NUNCA publicar, editar ou sobrescrever** relatórios no Power BI Desktop ou Power BI Service.
2. **NUNCA commitar na raiz do diretório do usuário** (`C:\Users\<usuario>`); validar a raiz Git com `scripts/preflight-check.py` antes de qualquer ação.
3. **NUNCA gravar dados reais de negócio, nomes de clientes/parceiros, credenciais ou caminhos pessoais** no Git — todos os testes do framework usam fixtures sintéticas genéricas.
4. **NUNCA inventar relacionamentos, NUNCA substituir coluna/medida ausente por nome parecido** e **NUNCA marcar um indicador como `HOMOLOGATED`** sem `dados.json` consultado + referência oficial do Power BI Desktop sob filtros equivalentes.
5. **Fallback sem shell no Windows (`BaseContainer`):** se a sandbox do Copilot bloquear comandos de terminal no VS Code, rode localmente no PowerShell:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\run-local-gates.ps1
   ```
   e peça ao Copilot para ler `.tmp-last-run.log` (ignorado pelo `.gitignore`).

---

## Fluxo Auditável em 7 Etapas

### Etapa 1 — Preflight Operacional & Raiz Git
```bash
python scripts/preflight-check.py --offline
```
- Bloqueia imediatamente `UNSAFE_GIT_ROOT` (raiz Git igual à pasta home).
- Verifica Python >= 3.11, UTF-8, `pbixray`, Node.js e pré-requisitos separados de erros de código.

### Etapa 2 — Proveniência SHA-256 & Inventário Fiel (Zero Mistura de Versões)
- Fixe o `.pbit`/`.pbix` autoritativo por relatório antes de gerar qualquer saída.
- `src/databricks_factory/powerbi/provenance.py` calcula `SHA-256` em streaming (chunks de 1 MiB) e conta relações exatas (`active`, `inactive`, `both_directions`, `many_to_many`) bloqueando mistura de revisões com `SOURCE_MISMATCH`.

### Etapa 3 — Diagnóstico E2E Offline (Orquestrador Único)
```bash
python scripts/pbi-migration-orchestrator.py --input caminho/modelo.pbit --out-dir out/<relatorio>_<YYYYMMDD>/
```
Inspecione `out/<relatorio>_<YYYYMMDD>/migration_readiness_report.json`:
- **Páginas vs. Bookmarks:** bookmarks ficam em `bookmarks[]` (controles de estado), nunca viram páginas falsas.
- **Referências Ausentes (`MISSING_COLUMN`, `MISSING_MEASURE`):** confirmar com o dono do modelo antes de prosseguir.
- **Medidas `translated` vs. `pending`:** `MANY_TO_MANY_BLOCKED`, `BIDIRECTIONAL_AMBIGUOUS`, `TREATAS_MULTICOLUMN_UNSUPPORTED`, `UNAGGREGATED_FUNNEL_BLOCKED` e `UNSUPPORTED_ROW_ITERATOR` ficam bloqueados sem aproximação silenciosa.
- **Saídas UI geradas:** `EChartsDashboard.tsx` (**Apache ECharts** com cross-filtering, dark/light e exportação PNG), `InteractiveControls.tsx` (slicers simultâneos + datas editáveis + bookmarks), `replica_preview.html` e `index.html` com proveniência por hash (zero links `file://`).

### Etapa 4 — Correções Semânticas & de Modelo via TDD
- Registre a mudança no fluxo da fábrica (`DEM-###` + contrato Intentwise no DGE-IF, ou `Task-Spec` selada antes do código no EDD).
- Escreva primeiro um teste sintético que falhe (RED), implemente a regra no framework (GREEN) e preserve 100% dos testes de segurança de moeda e privacidade.

### Etapa 5 — Consulta Databricks Segura e Retomável (`dados.json`)
```bash
python scripts/dbx-sql-executor.py --help
```
- Confirme **perfil, host e warehouse** antes de executar.
- Payloads trafegam exclusivamente via `stdin` (`--json -`) em `UTF-8` estrito (elimina `WinError 206` e `UnicodeDecodeError` CP1252 no Windows).
- `allow_warehouse_start=False` protege warehouses compartilhados; cada query grava checkpoint atômico (retomável por `sql_sha256`); conjuntos >50.000 linhas são marcados explicitamente como `truncated` (nunca silenciosamente).

### Etapa 6 — Homologação Read-Only contra o Power BI Desktop
```bash
# 1. Gerar sonda PowerShell read-only na porta local SSAS (zero GUI / zero Editor DAX)
python scripts/pbi-dax-homologator.py generate-probe --date-start 2026-01-01 --date-end 2026-11-11 --out-ps1 out/probe.ps1

# 2. Comparar origin.json (Desktop) vs dados.json (Databricks) exigindo paridade de contexto
python scripts/pbi-dax-homologator.py compare --origin out/origin.json --target out/dados.json
```
- A taxonomia única (`PENDING`, `TRANSLATED`, `EXECUTED`, `COMPARED`, `DIVERGENT`, `HOMOLOGATED`) impede qualquer falso positivo: só marca `HOMOLOGATED` com referência oficial do Desktop, contexto de filtros equivalente, linhagem 100% `confirmed`, dados sem truncamento e tolerância atendida.

### Etapa 7 — UI Moderna React (Apache ECharts + TanStack Table) & Preview HTTP UTF-8
```bash
# Validar ausência de mojibake UTF-8/CP1252
python scripts/pbi-preview-server.py check-utf8 out/

# Servir preview local seguro em loopback 127.0.0.1
python scripts/pbi-preview-server.py serve --dir out/ --port 8088

# Rodar o React BI App moderno (Apache ECharts + TanStack Table)
cd apps/orders_bi_app && npm install && npm run typecheck && npm run build
```

---

## Prompt Pronto para o Copilot CLI no Trabalho

```text
Leia AGENTS.md, docs/USER-PLAYBOOK.md e docs/COPILOT-CLI-MIGRATION-RUNBOOK.md antes de executar qualquer comando.

Regras obrigatórias:
1. NUNCA publique, edite ou sobrescreva relatórios no Power BI Desktop/Service.
2. NUNCA commite na raiz do diretório do usuário nem grave dados/nomes reais de clientes no Git.
3. NUNCA invente relacionamentos, NUNCA substitua coluna ausente por nome parecido e NUNCA marque um indicador como HOMOLOGATED sem dados.json consultado + referência do Power BI Desktop sob filtros equivalentes.
4. Se o terminal estiver bloqueado por BaseContainer, instrua-me a rodar `powershell -ExecutionPolicy Bypass -File scripts\run-local-gates.ps1` e leia `.tmp-last-run.log`.

Execute fase a fase e pare ao final de cada uma com [VERIFICADO], [PENDENTE/BLOQUEADO] e [PRÓXIMA AÇÃO]:
- FASE 1: rode `python scripts/preflight-check.py --offline` e `python scripts/pbi-migration-orchestrator.py --input "<arquivo.pbit>" --out-dir "out/<relatorio>_<YYYYMMDD>/"`; resuma SHA-256, páginas vs. bookmarks, relações exatas, referências ausentes, medidas translated/pending e coverage_matrix.
- FASE 2: proponha em TDD (testes sintéticos RED -> GREEN) as correções semânticas/UI necessárias usando o padrão React Apache ECharts + TanStack Table (`apps/orders_bi_app` e `EChartsDashboard.tsx`) e aguarde minha aprovação.
- FASE 3: após confirmação de perfil/host/warehouse, execute consultas via `scripts/dbx-sql-executor.py`, gere probes SSAS via `scripts/pbi-dax-homologator.py`, compare com a taxonomia única e valide UTF-8 com `scripts/pbi-preview-server.py check-utf8`.
```

---

## Checklist Honesto de Evolução Futura (Pós-v5.4.0)

| Item | Status Atual | Próximo Passo para Escala Corporativa |
| :--- | :--- | :--- |
| **Wheelhouse offline Windows (`pbixray`/`numpy`/`pandas`)** | Pendente | Gerar pasta `wheels/` (`pip download --only-binary=:all:`) para redes com proxy/SSL inspection |
| **QA Visual Automatizado (`Playwright`)** | Pendente | Adicionar testes opcionais de viewport (1920px/1366px), clique real em slicers/bookmarks e diff visual |
| **Tabela-ponte M:N & CTEs para `SUMX`/`RANKX`** | Bloqueado com segurança (`pending`) | Implementar gerador guiado de tabela-ponte e CTE em 2 etapas com aprovação humana |
| **Mapeamento automático M → Unity Catalog** | Parcial (calendário dinâmico pronto) | Extrair `Databricks.Catalogs`/`Sql.Database` do `DataMashup` para confirmar `uc_mappings` |
| **Pacote Python compartilhado (`databricks-factory-core`)** | Espelhado nos 2 repos | Extrair `src/databricks_factory/powerbi/` para pacote instalável único |
