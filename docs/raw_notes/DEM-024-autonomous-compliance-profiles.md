# DEM-024 — Perfis de Compliance Autônomos (Skills, Hooks & Rastro em Arquivo: `standard` → `no-hooks` → `zero-trace`)

## Pedido do Usuário
- Suportar os 3 perfis de operação em relação a **Skills, Hooks e Rastro em Arquivo**:
  1. `standard` (Perfil 1 — Completo: Skills + Hooks + Rastro em arquivo) — **ponto de partida padrão**.
  2. `no-hooks` (Perfil 2 — Só Skills + Gates de CI, sem Hooks locais/IDE).
  3. `zero-trace` (Perfil 3 — Corporativo Restrito: sem Hooks e sem rastro sensível em arquivo, gravando apenas metadados sanitizados + SHA-256).
- **Seleção autônoma por sistema:** começar sempre pelo Perfil 1 (`standard`) e adaptar automaticamente para `no-hooks` (ex.: Windows restrito / `BaseContainer` / `ConstrainedLanguage` / runtime `databricks-apps` / `FACTORY_ALLOW_HOOKS=0`) ou `zero-trace` (ex.: política DLP/PII estrita, `FACTORY_ALLOW_FILE_TRACE=0` ou filesystem somente leitura), mantendo alternância **100% reversível sem perda de arquivos** (`.github/hooks` ↔ `.github/hooks.disabled`).
- Expor o perfil ativo no Portal Unificado (`/api/portal/status` + sidebar) e documentar no `README.md`, `USER-PLAYBOOK.md` e Deck 06 (`v5.6.2`).
