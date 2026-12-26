#!/usr/bin/env bash
set -euo pipefail

# Deploy self-contained do Portal Dual (Fábrica Agêntica + Estúdio Power BI) em 1 único slot de Databricks App.
# Uso: bash apps/factory_portal/deploy-databricks-app.sh [dev|hml|prod] [dbx-workshop]

TARGET="${1:-dev}"
PROFILE="${2:-dbx-workshop}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
STAGE_DIR="/tmp/fabrica-portal-stage-${TARGET}"

echo "=== [1/4] Preparando bundle self-contained em ${STAGE_DIR} ==="
rm -rf "$STAGE_DIR" && mkdir -p "$STAGE_DIR"

cp "$SCRIPT_DIR/app.yaml" "$STAGE_DIR/"
cp "$SCRIPT_DIR/databricks.yml" "$STAGE_DIR/"
cp "$SCRIPT_DIR/requirements.txt" "$STAGE_DIR/"
cp -R "$SCRIPT_DIR/server" "$STAGE_DIR/server"
cp -R "$SCRIPT_DIR/public" "$STAGE_DIR/public"
cp -R "$SCRIPT_DIR/config" "$STAGE_DIR/config"

# Inclui artefatos essenciais da fábrica para que todos os 8 passos funcionem ao vivo na nuvem
for item in scripts ontology bi docs delivery-graph resources src whyloom.yaml; do
  if [ -e "$REPO_ROOT/$item" ]; then
    cp -R "$REPO_ROOT/$item" "$STAGE_DIR/$item"
  fi
done
rm -rf "$STAGE_DIR/scripts/__pycache__" "$STAGE_DIR/src/databricks_factory/__pycache__"

# Inclui o extrator TMDL (necessário para metric_parity.py / pbi-parity no Databricks Apps)
if [ -f "$REPO_ROOT/.agents/skills/powerbi-reverse-engineer/scripts/extract_model_semantics.py" ]; then
  mkdir -p "$STAGE_DIR/.agents/skills/powerbi-reverse-engineer/scripts"
  cp "$REPO_ROOT/.agents/skills/powerbi-reverse-engineer/scripts/extract_model_semantics.py" \
     "$STAGE_DIR/.agents/skills/powerbi-reverse-engineer/scripts/extract_model_semantics.py"
fi

# Espelha server/config em apps/factory_portal/ para genie-parity-5way e bi-e2e-reconciliation dentro do container
mkdir -p "$STAGE_DIR/apps/factory_portal"
cp -R "$SCRIPT_DIR/server" "$STAGE_DIR/apps/factory_portal/server"
cp -R "$SCRIPT_DIR/config" "$STAGE_DIR/apps/factory_portal/config"

if [ -d "$REPO_ROOT/apps/orders_bi_app" ]; then
  if [ "${SKIP_BI_BUILD:-0}" != "1" ]; then
    echo "  -> Compilando frontend React apps/orders_bi_app (npm run build)..."
    (
      cd "$REPO_ROOT/apps/orders_bi_app"
      if [ ! -d node_modules ]; then
        if [ -f package-lock.json ]; then
          npm ci --no-audit --no-fund
        else
          npm install --no-audit --no-fund
        fi
      fi
      npm run build
    )
  fi
  if [ ! -f "$REPO_ROOT/apps/orders_bi_app/dist/index.html" ]; then
    echo "ERRO: apps/orders_bi_app/dist/index.html não encontrado após o build; deploy abortado." >&2
    exit 1
  fi
  mkdir -p "$STAGE_DIR/apps/orders_bi_app"
  cp -R "$REPO_ROOT/apps/orders_bi_app/dist" "$STAGE_DIR/apps/orders_bi_app/dist"
  cp -R "$REPO_ROOT/apps/orders_bi_app/server" "$STAGE_DIR/apps/orders_bi_app/server"
  cp -R "$REPO_ROOT/apps/orders_bi_app/config" "$STAGE_DIR/apps/orders_bi_app/config"
else
  echo "ERRO: diretório apps/orders_bi_app não encontrado; deploy abortado." >&2
  exit 1
fi

# Em dev, permite autodescoberta do SQL Warehouse do profile se DATABRICKS_WAREHOUSE_ID não foi exportado
if [ -z "${DATABRICKS_WAREHOUSE_ID:-}" ] && [ "$TARGET" = "dev" ]; then
  DATABRICKS_WAREHOUSE_ID="$(databricks warehouses list --profile "$PROFILE" -o json 2>/dev/null | python3 -c "import json,sys; ws=json.load(sys.stdin); print(ws[0]['id'] if ws else '')" || true)"
  export DATABRICKS_WAREHOUSE_ID
fi

# Valida target (exige warehouse_id em dev/hml/prod, bloqueia vazamento de dev) e renderiza configs do target no stage
PY_BIN="${REPO_ROOT}/.venv/bin/python"
[ -x "$PY_BIN" ] || PY_BIN="python3"
"$PY_BIN" "$REPO_ROOT/scripts/resolve-target-config.py" \
  --repo-root "$REPO_ROOT" \
  --target "$TARGET" \
  --warehouse-id "${DATABRICKS_WAREHOUSE_ID:-}" \
  --render-dir "$STAGE_DIR" >/dev/null
cp "$STAGE_DIR/apps/factory_portal/config/metric-views/definitions.json" "$STAGE_DIR/config/metric-views/definitions.json"

# Smoke test local completo do bundle staged antes de subir (Node + pbi-parity + genie-parity-5way)
node "$STAGE_DIR/server/index.mjs" --smoke >/dev/null
"$PY_BIN" "$STAGE_DIR/src/databricks_factory/metrics/metric_parity.py" --repo-root "$STAGE_DIR" >/dev/null
"$PY_BIN" "$STAGE_DIR/scripts/genie-parity-validator.py" --repo-root "$STAGE_DIR" >/dev/null
echo "  ✓ Bundle staged validado localmente (--smoke + metric_parity + genie-parity OK, target=${TARGET})"

WH_VAR_ARGS=()
if [ -n "${DATABRICKS_WAREHOUSE_ID:-}" ]; then
  WH_VAR_ARGS+=(--var "warehouse_id=${DATABRICKS_WAREHOUSE_ID}")
fi

echo "=== [2/4] Validando DABs --strict (target=${TARGET}, profile=${PROFILE}) ==="
(cd "$STAGE_DIR" && databricks bundle validate --strict --target "$TARGET" --profile "$PROFILE" "${WH_VAR_ARGS[@]}")

echo "=== [3/4] Fazendo deploy do Databricks App (fabrica-dge-portal-${TARGET}) ==="
(cd "$STAGE_DIR" && databricks bundle deploy --target "$TARGET" --profile "$PROFILE" "${WH_VAR_ARGS[@]}")

echo "=== [4/4] Iniciando e implantando código no Databricks App ==="
(cd "$STAGE_DIR" && databricks bundle run factory_portal --target "$TARGET" --profile "$PROFILE" "${WH_VAR_ARGS[@]}")

echo "=== Status final do App ==="
APP_NAME=$(grep -E "^\s+name:\s+fabrica-" "$STAGE_DIR/databricks.yml" | tail -n1 | awk '{print $2}' | sed "s/\${bundle.target}/${TARGET}/g")
databricks apps get "$APP_NAME" --profile "$PROFILE" -o json
