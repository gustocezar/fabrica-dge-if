# DEM-016 — Gráficos Dinâmicos Apache ECharts + TanStack Table no React BI App, Codegen ECharts e Runbook Copilot CLI

**Origem:** solicitação explícita do usuário para substituir os gráficos estáticos simples em HTML/SVG por visualizações dinâmicas, modernas e sofisticadas em React (Apache ECharts + TanStack Table) e incluir o passo a passo oficial para execução via Copilot CLI no ambiente corporativo Windows.

**Escopo:**
1. **React BI App Sofisticado (`apps/orders_bi_app/`):** adicionar `echarts`, `@tanstack/react-table` e `lucide-react`, criar `EChartCanvas.tsx`, `ExecutiveCharts.tsx` (combo Barra+Linha com eixo secundário de Margem %, Donut interativo de participação e gráfico de Ticket Médio com **cross-filtering ao clicar** e exportação PNG), `LineageDataTable.tsx` (busca, ordenação, totalização e exportação CSV), toggle Dark/Light e alternador de visão (bookmarks de estado), compilado com `tsc --noEmit && vite build`.
2. **Codegen ECharts para Relatórios Migrados (`src/databricks_factory/powerbi/echarts_codegen.py` + `scripts/pbi-migration-orchestrator.py`):** gerar `EChartsDashboard.tsx` dinâmico (com cross-filtering, dark/light e proteção contra ausência de `dados.json`) para qualquer `.pbit` migrado.
3. **Runbook Oficial Copilot CLI (`docs/COPILOT-CLI-MIGRATION-RUNBOOK.md`):** passo a passo auditável de 7 fases + prompt pronto para o Copilot CLI no Windows corporativo (incluindo fallback `BaseContainer` e checklist de maturidade).
