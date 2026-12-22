#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Uso: ./scripts/archive-delivery.sh DEM-001 [slides|report|walkthrough|diagram] [--keep-root]" >&2
  exit 1
fi

DEM_ID="$1"
MODE="${2:-slides}"
KEEP_ROOT="${3:-}"
DATE_STR="$(date +%Y-%m-%d)"
TARGET_DIR="docs/architecture/v${DATE_STR}-${DEM_ID}"

mkdir -p "$TARGET_DIR"

if [ -f "architecture-diagram.html" ]; then
  DEST="${TARGET_DIR}/${DEM_ID}-${MODE}.html"
  if [ -f "$DEST" ]; then
    REV=2
    while [ -f "${TARGET_DIR}/${DEM_ID}-${MODE}-r${REV}.html" ]; do
      REV=$((REV + 1))
    done
    DEST="${TARGET_DIR}/${DEM_ID}-${MODE}-r${REV}.html"
  fi
  cp "architecture-diagram.html" "$DEST"
  echo "Arquivado (sem sobrescrita): $DEST"
  if [ "$KEEP_ROOT" != "--keep-root" ]; then
    rm -f "architecture-diagram.html"
    echo "Removido rascunho da raiz (architecture-diagram.html) após arquivamento seguro."
  fi
else
  echo "Aviso: architecture-diagram.html não encontrado na raiz (rode /archflow-${MODE} antes)."
fi

if command -v npx >/dev/null 2>&1 && [ -f "delivery-graph/graph.json" ]; then
  npx dge status --save >/dev/null
  LATEST_STATUS="$(ls -t delivery-graph/reports/status-*.md 2>/dev/null | head -n 1 || true)"
  if [ -n "$LATEST_STATUS" ]; then
    cp "$LATEST_STATUS" "${TARGET_DIR}/${DEM_ID}-graph-status.md"
    echo "Arquivado: ${TARGET_DIR}/${DEM_ID}-graph-status.md"
  fi
fi

if [ -x ".venv/bin/whyloom" ]; then
  .venv/bin/whyloom map --output "${TARGET_DIR}/${DEM_ID}-whyloom-map.html" >/dev/null
  echo "Arquivado: ${TARGET_DIR}/${DEM_ID}-whyloom-map.html"
fi

echo "Snapshot imutável concluído em ${TARGET_DIR}/"
