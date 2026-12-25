#!/usr/bin/env bash
set -euo pipefail

echo "================================================================"
echo "  Fábrica Agêntica DGE-IF — Linux Docker QA Suite"
echo "  OS: $(uname -s) $(uname -m) | Python: $(python3 --version) | Node: $(node --version)"
echo "================================================================"

echo "[1/12] Ruff lint + Pytest completo (Medallion, FinOps, Power BI-as-Code, Regressão R1–R6, Genie 5-Way, Portal E2E, Audit Gates)..."
ruff check src tests
python3 -m pytest -v

echo "[2/12] Factory Spec Validator..."
python3 scripts/validate-factory-spec.py

echo "[3/12] FinOps Policy Gate..."
python3 src/databricks_factory/finops/finops_gate.py

echo "[4/12] Power BI-as-Code Gate (PBIP + TMDL + PBIR 2.15.0 --strict)..."
python3 scripts/pbi-tmdl-gate.py --project-dir bi/orders_executive --strict

echo "[5/12] Power BI DAX ↔ Unity Catalog Metric View Parity (30/30 slices)..."
python3 src/databricks_factory/metrics/metric_parity.py --repo-root .

echo "[6/12] Power BI-as-Code E2E em Linux (add-measure PBIR 2.15 → gate --strict → package-pbip → pbi-to-html)..."
TMP_PBI="/tmp/pbi-docker-e2e"
rm -rf "$TMP_PBI" && mkdir -p "$TMP_PBI"
cp -R bi/orders_executive "$TMP_PBI/orders_copy"
python3 scripts/pbi-add-measure.py \
  --project-dir "$TMP_PBI/orders_copy" \
  --name "Docker Margin Check" \
  --expression "DIVIDE([Net Revenue], [Gross Revenue], 0)" \
  --format-string "0.0%" >/dev/null
python3 scripts/pbi-tmdl-gate.py --project-dir "$TMP_PBI/orders_copy" --strict >/dev/null
python3 scripts/pbi-pbit-studio.py package-pbip \
  --project-dir "$TMP_PBI/orders_copy" \
  --output "$TMP_PBI/orders_modified_pbip.zip" >/dev/null
python3 scripts/pbi-to-html.py --repo-root . --project-dir bi/orders_executive >/dev/null
echo "  ✓ PBIP/TMDL/PBIR 2.15.0 modificado via código, revalidado --strict, empacotado (.zip) e migrado para Web!"

echo "[7/12] Power BI Regression & Dashboard Recreation Suite (R1–R6: Mutação, Layout, Drift, Fault Injection, .pbit/.pbip Rebuild)..."
python3 scripts/pbi-regression.py run-suite --project-dir bi/orders_executive

echo "[8/12] Autonomous 4-Way BI Reconciliation (Power BI DAX ↔ UC Metric View ↔ React API ↔ HTML)..."
python3 scripts/bi-e2e-reconciliation.py reconcile --repo-root .

echo "[9/12] Ontology Layer & Databricks Genie Readiness Gate (100/100)..."
python3 scripts/ontology-engine.py validate --repo-root .

echo "[10/12] Ontology-Guided Power BI Assessment & Approved Auto-Fix Closed-Loop Gate..."
python3 scripts/pbi-assessment.py demo-closed-loop --repo-root .

echo "[11/12] Autonomous 5-Way Genie Parity Validator (Power BI ↔ UC Metric View ↔ Genie ↔ React ↔ HTML)..."
python3 scripts/genie-parity-validator.py --repo-root .

echo "[12/12] Live HTTP Verification dentro do Container (Cockpit :4175 + BI App :4180 + Portal Unificado :4185)..."
HOST=127.0.0.1 PORT=4175 node apps/cockpit/server/index.mjs >/tmp/cockpit.log 2>&1 &
PID_COCKPIT=$!
HOST=127.0.0.1 PORT=4180 node apps/orders_bi_app/server/index.mjs >/tmp/biapp.log 2>&1 &
PID_BIAPP=$!
HOST=127.0.0.1 PORT=4185 node apps/factory_portal/server/index.mjs >/tmp/portal.log 2>&1 &
PID_PORTAL=$!
trap 'kill $PID_COCKPIT $PID_BIAPP $PID_PORTAL 2>/dev/null || true' EXIT

sleep 1.5
curl -fsS http://127.0.0.1:4175/api/health | python3 -c "import json,sys; d=json.load(sys.stdin); assert d['ok'] is True and d['framework']=='DGE-IF', d"
curl -fsS http://127.0.0.1:4175/api/snapshot | python3 -c "import json,sys; d=json.load(sys.stdin); assert 'DGE-IF' in d['framework'] and len(d['graph']['nodes'])>=8, d"
curl -fsS http://127.0.0.1:4180/api/health | python3 -c "import json,sys; d=json.load(sys.stdin); assert d['ok'] is True and d['metricSource'].endswith('orders_executive_metrics'), d"
curl -fsS "http://127.0.0.1:4180/api/metric-view/orders_executive?country=BR&year=2026" | python3 -c "import json,sys; d=json.load(sys.stdin); assert d['summary']['netRevenue']==486000 and d['parity']['passed'] is True, d"
curl -fsS "http://127.0.0.1:4180/api/metric-view/orders_executive?country=MX&year=2025" | python3 -c "import json,sys; d=json.load(sys.stdin); assert d['rowCount']==0, d"
curl -fsS http://127.0.0.1:4180/ | grep -qi "Orders Executive"
curl -fsS http://127.0.0.1:4185/api/portal/status | python3 -c "import json,sys; d=json.load(sys.stdin); assert d['ok'] is True and d['dualMode']['databricksAppsSingleSlot'] is True, d"
curl -fsS http://127.0.0.1:4185/demo-pbi | grep -qi "OrdersExecutiveRebuilt"
curl -fsS -X POST http://127.0.0.1:4185/api/portal/action -H "Content-Type: application/json" -d '{"action":"pbi-regression"}' | python3 -c "import json,sys; d=json.load(sys.stdin); r=json.loads(d['stdout']); assert d['ok'] and r['layers_passed']==6, d"
echo "  ✓ Cockpit (:4175), Orders BI App (:4180) e Portal Unificado (:4185) responderam HTTP 200 com payloads validados!"

echo "================================================================"
echo "  ✅ ALL 12 LINUX DOCKER QA GATES PASSED (100%)"
echo "================================================================"
