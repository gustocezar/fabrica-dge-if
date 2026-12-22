#!/usr/bin/env bash
set -euo pipefail

# Onboarding Brownfield determinístico (Zero LLM na 1ª passada)
# Ordem ótima: Whyloom onboard -> propose -> report -> map -> DGE validate
echo "=== 1/5 Whyloom Onboard (mapeamento estrutural determinístico) ==="
.venv/bin/whyloom onboard --root . || .venv/bin/whyloom index

echo "=== 2/5 Whyloom Propose (extrair WHY:/DECISION:/HACK: do código legado) ==="
.venv/bin/whyloom propose || true

echo "=== 3/5 Whyloom Report (identificar god nodes & acoplamento) ==="
mkdir -p docs/architecture
.venv/bin/whyloom report --output docs/architecture/GRAPH_REPORT.md 2>/dev/null || .venv/bin/whyloom report || true

echo "=== 4/5 Whyloom Map HTML ==="
.venv/bin/whyloom map --output docs/architecture/latest-whyloom-map.html

echo "=== 5/5 Próximos passos recomendados no agente (Copilot / Codex / Antigravity) ==="
echo "  1) Rode /explore para gerar o Codebase Map read-only"
echo "  2) Rode /archflow-walkthrough para visualizar o fluxo Medallion do legado"
echo "  3) (Opcional repos grandes/PMs) Rode /understand-domain via Understand-Anything"
echo "ONBOARDING_BROWNFIELD=OK"
