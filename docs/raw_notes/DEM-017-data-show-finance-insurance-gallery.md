# DEM-017 — Módulo Data Show: Vitrine Estilo Netflix de Modelos Financeiros & Seguros Animados (ECharts + Framer Motion + TanStack Table)

**Origem:** solicitação explícita do usuário para criar o módulo **Data Show** — uma vitrine estilo Netflix de modelos sofisticados, modernos e animados para o nicho de **Finanças e Seguros**, com visões agênticas financeiras do simples ao complexo sobre os dados reais governados.

**Escopo:**
1. **Catálogo & Roteador Agêntico Python (`src/databricks_factory/powerbi/data_show.py` + integração em `scripts/pbi-universal-engine.py`):** 6 modelos oficiais do **Data Show** (`c-level-boardroom`, `finance-pl-waterfall`, `insurance-underwriting-funnel`, `operational-command-center`, `agentic-financial-copilot`, `audit-lineage-inspector`), filtros por categoria/complexidade e roteador determinístico PT-BR de intenção financeira (`route_agentic_intent`).
2. **Módulo React Data Show (`apps/orders_bi_app/src/components/datashow/` + `framer-motion`):** vitrine interativa estilo Netflix com cartões animados, filtros por perfil/complexidade, barra agêntica em linguagem natural, 5 gráficos institucionais adicionais em Apache ECharts (Waterfall P&L, Gauge de Margem vs. Meta, Funil de Subscrição/Seguros, Radar de Risco/Carteira e Bubble/Scatter Operacional) com *cross-filtering* e transições suaves `AnimatePresence`.
3. **Integridade & QA Visual:** preservação estrita de todas as regras de moeda nativa/BRL (`mixedCurrencies`, `byCurrency`, sem soma mista), `tsc --noEmit && vite build`, TDD RED → GREEN e QA visual real no navegador.
