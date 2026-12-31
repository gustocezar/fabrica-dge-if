# DEM-019 — Consolidação de Maturidade Release v5.5.0 (Data Show + Portal UX + Code-Splitting + Flow-Gate v2/v3 + Docs/Decks)

Data: 2026-12-31
Escopo: Consolidação da release oficial **v5.5.0** sobre os marcos `DEM-016` (Apache ECharts + TanStack Table + Runbook Copilot CLI), `DEM-017` (Módulo Data Show com 6 modelos Finance & Insurance + Framer Motion) e `DEM-018` (13 correções UX de usuário novo no painel):

1. **A2 — Performance React & UX do Factory Portal:**
   - Code-splitting (`manualChunks`) em `apps/orders_bi_app/vite.config.ts` separando `echarts`, `framer-motion`, `tanstack-table` e `lucide` em chunks dedicados (eliminando chunk monolítico de 1,5 MB no app).
   - Auditoria UX do `apps/factory_portal`:
     - Corrigir link quebrado `<workspace-host>` / `<GENIE_SPACE_ID>` no Estúdio Power BI Passo 3 (desabilitar e orientar configuração quando placeholder).
     - Expor os **6 modelos Data Show (Finanças & Seguros)** no Estúdio Power BI Passo 2 (`Modo C`) + acesso direto ao `/bi/` Data Show ao vivo.
     - Tornar o sidebar responsivo recolhível em `<= 980px` (evitando parede vertical de 687px acima do `<main>`).
     - Alinhar rótulos `"5 Pontas"` no Passo 4, adicionar `aria-label` em `<select>` / `<input type="file">` e espaçamento nítido na lista de commits Git.
2. **A4 — Compatibilidade HMAC `v2`/`v3` no `scripts/validate-factory-flow-gate.py`:**
   - Aceitar assinaturas válidas `hmac-sha256-v2` e `hmac-sha256-v3` sem relaxar entropia mínima nem verificação do CLI.
3. **A3 — Sincronia `v5.5.0` de Specs, Documentação, Apresentações e Release:**
   - Atualizar `docs/spec/factory-blueprint.yaml` (`spec_version: "5.5.0"`), `README.md`, `docs/USER-PLAYBOOK.md`, `docs/RELEASE-v5.0-AUDIT.md`, `scripts/setup-windows.ps1`, `apps/factory_portal` e apresentações `docs/architecture/01..05.html` + `apresentacoes/{01..05,index}.html`, preservando todas as tags históricas imutáveis (`v5.2.0`, `v5.3.0`, `v5.3.1`, `v5.4.0`) e escopo honesto não verificado (`hml`/`prod` e renovação Genie antes de `02/01/2027`).
