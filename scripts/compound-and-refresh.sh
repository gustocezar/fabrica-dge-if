#!/usr/bin/env bash
set -euo pipefail

# Loop unificado de Aprendizado -> Atualização de Grafos (Whyloom + DGE)
echo "=== 1/4 Verificar arquivos alterados sem rationale (Whyloom) ==="
.venv/bin/whyloom learnings --changed || true

echo "=== 2/4 Validar e reindexar grafo Whyloom + atualizar mapa HTML ==="
.venv/bin/whyloom validate
.venv/bin/whyloom index
mkdir -p docs/architecture
.venv/bin/whyloom map --output docs/architecture/latest-whyloom-map.html

echo "=== 3/4 Listar aprendizados DGE indexados para próximas demandas ==="
npx dge learnings

echo "=== 4/4 Atualizar status & viewer do Delivery Graph ==="
npx dge status --save
npx dge validate
echo "COMPOUND_AND_REFRESH=OK"
