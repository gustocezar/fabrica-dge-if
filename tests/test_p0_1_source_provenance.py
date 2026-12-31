"""Bloco 1 — P0.1 (TDD): Manifesto de proveniência SHA-256, inventário exato de relações e trava contra mistura de fontes."""

from __future__ import annotations

import importlib.util
import json
import zipfile
from pathlib import Path

from databricks_factory.powerbi.provenance import (
    build_source_manifest,
    inspect_archive_selectively,
    verify_source_compatibility,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _make_synthetic_pbit(
    path: Path,
    *,
    tables: list[dict],
    relationships: list[dict],
    extra_layout_title: str = "Sales Overview",
) -> Path:
    schema = {"compatibilityLevel": 1567, "model": {"tables": tables, "relationships": relationships}}
    layout = {
        "id": 0,
        "sections": [
            {
                "name": "sec_overview",
                "displayName": extra_layout_title,
                "width": 1280,
                "height": 720,
                "visualContainers": [],
            }
        ],
    }
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("DataModelSchema", json.dumps(schema).encode("utf-16-le"))
        zf.writestr("Report/Layout", json.dumps(layout).encode("utf-16-le"))
    return path


def test_p0_1_build_source_manifest_counts_exact_relationships_without_inventing(tmp_path: Path) -> None:
    tables = [
        {"name": "fact_sales", "columns": [{"name": "branch_id"}, {"name": "product_id"}, {"name": "amount"}], "measures": [{"name": "Total Sales", "expression": "SUM(fact_sales[amount])"}]},
        {"name": "dim_branch", "columns": [{"name": "branch_id"}, {"name": "branch_name"}], "measures": []},
        {"name": "dim_product", "columns": [{"name": "product_id"}, {"name": "category"}], "measures": []},
    ]
    relationships = [
        {
            "name": "rel_branch_active",
            "fromTable": "fact_sales",
            "fromColumn": "branch_id",
            "toTable": "dim_branch",
            "toColumn": "branch_id",
            "isActive": True,
            "crossFilteringBehavior": "oneDirection",
            "fromCardinality": "many",
            "toCardinality": "one",
        },
        {
            "name": "rel_product_m2m_bidir",
            "fromTable": "fact_sales",
            "fromColumn": "product_id",
            "toTable": "dim_product",
            "toColumn": "product_id",
            "isActive": False,
            "crossFilteringBehavior": "bothDirections",
            "fromCardinality": "many",
            "toCardinality": "many",
        },
    ]
    pbit = _make_synthetic_pbit(tmp_path / "rev_a.pbit", tables=tables, relationships=relationships)
    manifest = build_source_manifest(pbit)

    assert len(manifest["sha256"]) == 64
    assert manifest["artifact_type"] == ".pbit"
    assert manifest["file_size_bytes"] == pbit.stat().st_size
    assert manifest["model_inventory"]["tables_count"] == 3
    assert manifest["model_inventory"]["measures_count"] == 1
    rel_sum = manifest["model_inventory"]["relationships"]
    assert rel_sum["total"] == 2
    assert rel_sum["active"] == 1
    assert rel_sum["inactive"] == 1
    assert rel_sum["both_directions"] == 1
    assert rel_sum["many_to_many"] == 1
    # Relação ativa unidirecional não deve ser marcada como bidirecional
    branch_rel = next(r for r in rel_sum["items"] if r["name"] == "rel_branch_active")
    assert branch_rel["cross_filtering"] == "oneDirection"
    assert branch_rel["is_active"] is True


def test_p0_1_verify_source_compatibility_blocks_mixed_revisions(tmp_path: Path) -> None:
    pbit_rev1 = _make_synthetic_pbit(
        tmp_path / "model_rev1.pbit",
        tables=[
            {"name": "fact_sales", "columns": [{"name": "branch_id"}], "measures": []},
            {"name": "dim_branch", "columns": [{"name": "branch_id"}], "measures": []},
        ],
        relationships=[
            {"name": "r1", "fromTable": "fact_sales", "fromColumn": "branch_id", "toTable": "dim_branch", "toColumn": "branch_id", "isActive": True, "crossFilteringBehavior": "oneDirection"},
        ],
    )
    pbit_rev2 = _make_synthetic_pbit(
        tmp_path / "model_rev2.pbit",
        tables=[
            {"name": "fact_sales", "columns": [{"name": "branch_id"}], "measures": []},
            {"name": "dim_branch", "columns": [{"name": "branch_id"}], "measures": []},
            {"name": "dim_segment", "columns": [{"name": "segment_id"}], "measures": []},
        ],
        relationships=[],
    )
    m1 = build_source_manifest(pbit_rev1)
    m2 = build_source_manifest(pbit_rev2)

    same = verify_source_compatibility(m1, m1)
    assert same["ok"] is True

    mixed = verify_source_compatibility(m1, m2)
    assert mixed["ok"] is False
    assert mixed["error_code"] == "SOURCE_MISMATCH"
    assert mixed["differences"], "Deve detalhar as divergências entre revisões"


def test_p0_1_selective_archive_inspection_and_universal_engine_manifest_emission(tmp_path: Path) -> None:
    pbit = _make_synthetic_pbit(
        tmp_path / "sample.pbit",
        tables=[{"name": "fact_orders", "columns": [{"name": "order_id"}], "measures": [{"name": "Orders", "expression": "COUNTROWS(fact_orders)"}]}],
        relationships=[],
    )
    info = inspect_archive_selectively(pbit)
    assert info["has_datamodel_schema"] is True
    assert info["has_legacy_layout"] is True
    assert info["exceeds_pbix_memory_warning"] is False

    spec = importlib.util.spec_from_file_location("pbi_universal_engine", REPO_ROOT / "scripts" / "pbi-universal-engine.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    out_zip = tmp_path / "out.pbip.zip"
    res = mod.extract_universal_to_tmdl(pbit, out_zip=out_zip)
    assert "source_manifest" in res
    assert len(res["source_manifest"]["sha256"]) == 64
    with zipfile.ZipFile(out_zip, "r") as zf:
        assert "source_manifest.json" in zf.namelist()
        embedded = json.loads(zf.read("source_manifest.json").decode("utf-8"))
        assert embedded["sha256"] == res["source_manifest"]["sha256"]
