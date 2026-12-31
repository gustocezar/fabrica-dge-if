"""TDD tests for v5.4.0: End-to-End Power BI Migration Readiness Orchestrator chaining Blocks 1-3."""

from __future__ import annotations

import importlib.util
import json
import zipfile
from pathlib import Path

from databricks_factory.powerbi.preview_server import validate_utf8_no_mojibake


def _load_orchestrator():
    script = Path(__file__).resolve().parents[1] / "scripts" / "pbi-migration-orchestrator.py"
    spec = importlib.util.spec_from_file_location("pbi_migration_orchestrator", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_synthetic_pbit(path: Path) -> Path:
    schema = {
        "model": {
            "tables": [
                {
                    "name": "fact_sales",
                    "columns": [
                        {"name": "order_id"},
                        {"name": "branch_id"},
                        {"name": "product_id"},
                        {"name": "net_amount"},
                    ],
                    "measures": [
                        {
                            "name": "Net Sales",
                            "expression": (
                                "VAR _Threshold = 50\n"
                                "RETURN CALCULATE(SUM(fact_sales[net_amount]), fact_sales[net_amount] >= _Threshold)"
                            ),
                        },
                        {
                            "name": "M2M Blocked Measure",
                            "expression": "SUM(fact_sales[net_amount])",
                        },
                    ],
                },
                {
                    "name": "dim_branch",
                    "columns": [{"name": "branch_id"}, {"name": "branch_name"}, {"name": "region"}],
                },
                {
                    "name": "dim_product",
                    "columns": [{"name": "product_id"}, {"name": "category"}],
                },
            ],
            "relationships": [
                {
                    "fromTable": "fact_sales",
                    "fromColumn": "branch_id",
                    "toTable": "dim_branch",
                    "toColumn": "branch_id",
                    "isActive": True,
                    "fromCardinality": "many",
                    "toCardinality": "one",
                    "crossFilteringBehavior": "oneDirection",
                },
                {
                    "fromTable": "fact_sales",
                    "fromColumn": "product_id",
                    "toTable": "dim_product",
                    "toColumn": "product_id",
                    "isActive": True,
                    "fromCardinality": "many",
                    "toCardinality": "many",
                    "crossFilteringBehavior": "bothDirections",
                },
            ],
        }
    }
    layout = {
        "config": json.dumps(
            {
                "bookmarks": [
                    {"name": "bm_summary", "displayName": "Visão Resumida"},
                    {"name": "bm_detail", "displayName": "Visão Detalhada"},
                ]
            }
        ),
        "sections": [
            {
                "name": "sec_overview",
                "displayName": "Resumo Executivo",
                "width": 1280,
                "height": 720,
                "visualContainers": [
                    {
                        "x": 20,
                        "y": 20,
                        "width": 300,
                        "height": 120,
                        "config": json.dumps(
                            {
                                "name": "vis_net_sales_card",
                                "singleVisual": {
                                    "visualType": "card",
                                    "prototypeQuery": {
                                        "From": [{"Name": "f", "Entity": "fact_sales"}],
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
                    },
                    {
                        "x": 340,
                        "y": 20,
                        "width": 300,
                        "height": 120,
                        "config": json.dumps(
                            {
                                "name": "vis_missing_ref",
                                "singleVisual": {
                                    "visualType": "slicer",
                                    "prototypeQuery": {
                                        "From": [{"Name": "b", "Entity": "dim_branch"}],
                                        "Select": [
                                            {
                                                "Column": {
                                                    "Expression": {"SourceRef": {"Source": "b"}},
                                                    "Property": "nonexistent_col",
                                                }
                                            }
                                        ],
                                    },
                                },
                            }
                        ),
                    },
                ],
            }
        ],
    }
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("DataModelSchema", json.dumps(schema).encode("utf-16-le"))
        zf.writestr("Report/Layout", json.dumps(layout).encode("utf-16-le"))
    return path


def test_e2e_orchestrator_chains_provenance_bookmarks_dax_lineage_taxonomy_and_utf8_preview(tmp_path: Path):
    pbit_path = _make_synthetic_pbit(tmp_path / "synthetic_sales.pbit")
    out_dir = tmp_path / "migration_bundle"

    orch = _load_orchestrator()
    report = orch.run_migration_pipeline(pbit_path, out_dir, framework_version="v5.4.0")

    # Block 1: SHA-256 provenance + exact relationship counts + bookmarks NOT turned into fake pages
    assert len(report["source_manifest"]["sha256"]) == 64
    assert report["source_manifest"]["model_inventory"]["relationships"]["many_to_many"] == 1
    assert report["layout_summary"]["pages_count"] == 1
    assert len(report["layout_summary"]["bookmarks"]) == 2

    # Block 2: DAX VAR resolution + strict reference validation + anti-false-positive homologation
    assert report["dax_translations"]["Net Sales"]["translation_status"] == "translated"
    assert report["reference_validation"]["ok"] is False
    assert any(i["code"] == "MISSING_COLUMN" and i["field"] == "nonexistent_col" for i in report["reference_validation"]["issues"])
    # Without dados.json and Desktop reference, HOMOLOGATED MUST be 0
    assert report["coverage_matrix"]["counts_by_state"]["HOMOLOGATED"] == 0
    assert report["coverage_matrix"]["all_homologated"] is False

    # Block 3: Generated artifacts exist, honest missing-data banner present, zero file:// links, zero mojibake
    assert (out_dir / "migration_readiness_report.json").is_file()
    assert (out_dir / "index.html").is_file()
    assert (out_dir / "replica_preview.html").is_file()
    assert (out_dir / "InteractiveControls.tsx").is_file()

    idx_html = (out_dir / "index.html").read_text(encoding="utf-8")
    assert "file://" not in idx_html
    assert report["source_manifest"]["sha256"][:12] in idx_html

    replica_html = (out_dir / "replica_preview.html").read_text(encoding="utf-8")
    assert "Sem dados consultados no Databricks" in replica_html
    assert "selectedSlicers" in replica_html
    assert 'data-control-kind="bookmark-state"' in replica_html
    assert "Um filtro por vez" not in replica_html

    utf8_check = validate_utf8_no_mojibake(out_dir)
    assert utf8_check["ok"] is True
