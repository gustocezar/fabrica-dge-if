"""TDD tests for DEM-016: Apache ECharts + TanStack Table in orders_bi_app, ECharts codegen, and Copilot CLI runbook."""

from __future__ import annotations

import importlib.util
import json
import zipfile
from pathlib import Path

from databricks_factory.powerbi.preview_server import validate_utf8_no_mojibake

REPO_ROOT = Path(__file__).resolve().parents[1]
BI_APP_DIR = REPO_ROOT / "apps" / "orders_bi_app"


def test_orders_bi_app_uses_echarts_tanstack_table_cross_filtering_and_dark_light():
    pkg = json.loads((BI_APP_DIR / "package.json").read_text(encoding="utf-8"))
    deps = pkg.get("dependencies", {})
    assert "echarts" in deps, "apps/orders_bi_app/package.json deve incluir echarts"
    assert "@tanstack/react-table" in deps, "apps/orders_bi_app/package.json deve incluir @tanstack/react-table"
    assert "lucide-react" in deps, "apps/orders_bi_app/package.json deve incluir lucide-react"

    canvas_tsx = (BI_APP_DIR / "src" / "components" / "EChartCanvas.tsx").read_text(encoding="utf-8")
    charts_tsx = (BI_APP_DIR / "src" / "components" / "ExecutiveCharts.tsx").read_text(encoding="utf-8")
    table_tsx = (BI_APP_DIR / "src" / "components" / "LineageDataTable.tsx").read_text(encoding="utf-8")
    app_tsx = (BI_APP_DIR / "src" / "App.tsx").read_text(encoding="utf-8")

    assert "echarts.init" in canvas_tsx
    assert "ResizeObserver" in canvas_tsx
    assert "saveAsImage" in charts_tsx or "getDataURL" in canvas_tsx
    assert "onSelectCountry" in charts_tsx
    assert "useReactTable" in table_tsx
    assert "getSortedRowModel" in table_tsx
    assert "exportCsv" in table_tsx or "text/csv" in table_tsx
    assert "data-theme" in app_tsx
    assert "ExecutiveCharts" in app_tsx
    assert "LineageDataTable" in app_tsx
    # Preserves strict currency safety invariants
    assert "mixedCurrencies" in app_tsx
    assert "byCurrency" in app_tsx
    assert "(R$)" not in app_tsx


def test_echarts_codegen_integrated_into_pbi_migration_orchestrator(tmp_path: Path):
    schema = {
        "model": {
            "tables": [
                {
                    "name": "fact_orders",
                    "columns": [{"name": "order_id"}, {"name": "region"}, {"name": "net_amount"}],
                    "measures": [{"name": "Net Sales", "expression": "SUM(fact_orders[net_amount])"}],
                }
            ],
            "relationships": [],
        }
    }
    layout = {
        "sections": [
            {
                "name": "sec_main",
                "displayName": "Visão Executiva",
                "visualContainers": [
                    {
                        "x": 10,
                        "y": 10,
                        "width": 300,
                        "height": 120,
                        "config": json.dumps(
                            {
                                "name": "vis_card_sales",
                                "singleVisual": {
                                    "visualType": "card",
                                    "prototypeQuery": {
                                        "From": [{"Name": "f", "Entity": "fact_orders"}],
                                        "Select": [
                                            {
                                                "Measure": {
                                                    "Expression": {"SourceRef": {"Source": "f"}},
                                                    "Property": "Net Sales",
                                                }
                                            }
                                        ],
                                    },
                                },
                            }
                        ),
                    }
                ],
            }
        ]
    }
    pbit = tmp_path / "demo_echarts.pbit"
    with zipfile.ZipFile(pbit, "w") as zf:
        zf.writestr("DataModelSchema", json.dumps(schema).encode("utf-16-le"))
        zf.writestr("Report/Layout", json.dumps(layout).encode("utf-16-le"))

    script = REPO_ROOT / "scripts" / "pbi-migration-orchestrator.py"
    spec = importlib.util.spec_from_file_location("pbi_mig_orch_echarts", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    out_dir = tmp_path / "out_echarts"
    report = mod.run_migration_pipeline(pbit, out_dir)
    assert report["ok"] is True

    dashboard_tsx = out_dir / "EChartsDashboard.tsx"
    assert dashboard_tsx.is_file(), "Orquestrador deve gerar EChartsDashboard.tsx"
    code = dashboard_tsx.read_text(encoding="utf-8")
    assert "echarts" in code
    assert "echarts.init" in code
    assert "saveAsImage" in code
    assert "selectedSlice" in code
    assert "Sem dados consultados no Databricks" in code
    assert validate_utf8_no_mojibake(out_dir)["ok"] is True


def test_copilot_cli_migration_runbook_complete_and_utf8_clean():
    runbook = REPO_ROOT / "docs" / "COPILOT-CLI-MIGRATION-RUNBOOK.md"
    assert runbook.is_file(), "docs/COPILOT-CLI-MIGRATION-RUNBOOK.md ausente"
    txt = runbook.read_text(encoding="utf-8")
    for token in (
        "preflight-check.py",
        "pbi-migration-orchestrator.py",
        "dbx-sql-executor.py",
        "pbi-dax-homologator.py",
        "pbi-preview-server.py",
        "BaseContainer",
        "Apache ECharts",
        "TanStack Table",
        "HOMOLOGATED",
    ):
        assert token in txt, f"Runbook deve referenciar {token}"
    assert validate_utf8_no_mojibake(runbook)["ok"] is True
