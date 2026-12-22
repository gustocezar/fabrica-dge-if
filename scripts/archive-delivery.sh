#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Uso: ./scripts/archive-delivery.sh DEM-001 [slides|report|walkthrough]" >&2
  exit 1
fi

DEM_ID="$1"
MODE="${2:-slides}"
DATE_STR="$(date +%Y-%m-%d)"
TARGET_DIR="docs/architecture/v${DATE_STR}-${DEM_ID}"

mkdir -p "$TARGET_DIR"

if [ -f "architecture-diagram.html" ]; then
  cp "architecture-diagram.html" "${TARGET_DIR}/${DEM_ID}-${MODE}.html"
  echo "Arquivado: ${TARGET_DIR}/${DEM_ID}-${MODE}.html"
else
  echo "Aviso: architecture-diagram.html não encontrado na raiz (rode /archflow-${MODE} antes)."
fi

npx dge status --save >/dev/null
LATEST_STATUS="$(ls -t delivery-graph/reports/status-*.md 2>/dev/null | head -n 1 || true)"
if [ -n "$LATEST_STATUS" ]; then
  cp "$LATEST_STATUS" "${TARGET_DIR}/${DEM_ID}-graph-status.md"
  echo "Arquivado: ${TARGET_DIR}/${DEM_ID}-graph-status.md"
fi

if [ -x ".venv/bin/whyloom" ]; then
  .venv/bin/whyloom map --output "${TARGET_DIR}/${DEM_ID}-whyloom-map.html" >/dev/null
  echo "Arquivado: ${TARGET_DIR}/${DEM_ID}-whyloom-map.html"
fi

echo "Snapshot concluído em ${TARGET_DIR}/"
