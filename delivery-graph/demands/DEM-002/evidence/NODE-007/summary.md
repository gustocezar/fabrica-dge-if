# NODE-007 Evidence

Node: Construir Databricks App React migrado do Power BI (L2)

## Items

- EVD-001 [command] satisfies `tsc --noEmit && vite build`: node --check apps/orders_bi_app/server/index.mjs passed
  - Artifact: artifacts/EVD-001-command.json
- EVD-002 [command] satisfies `tsc --noEmit && vite build`: npx tsc --noEmit && npm run build passed (0 TS errors, Vite bundle built in 290ms)
  - Artifact: artifacts/EVD-002-command.json
- EVD-003 [command] satisfies `tsc --noEmit && vite build`: sh -c cd apps/orders_bi_app && npx tsc --noEmit && npm run build passed
  - Artifact: artifacts/EVD-003-command.json
