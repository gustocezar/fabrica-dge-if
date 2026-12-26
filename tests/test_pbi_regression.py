"""Testes de Regressão Completa Power BI-as-Code (R1–R6): mutação de indicadores, bloqueios e recriação do dashboard."""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PBIP_DIR = REPO_ROOT / "bi" / "orders_executive"


def _load_regression():
    path = REPO_ROOT / "scripts" / "pbi-regression.py"
    spec = importlib.util.spec_from_file_location("pbi_regression", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_pbi_full_regression_suite_r1_to_r6_passes():
    reg = _load_regression()
    res = reg.run_full_regression_suite(PBIP_DIR)
    assert res["ok"] is True
    assert res["layers_passed"] == 6
    assert res["layers_total"] == 6
    assert res["results"]["R2_controlled_mutation_and_zero_drift"]["new_kpi_all_discount_amount"] is None
    assert res["results"]["R2_controlled_mutation_and_zero_drift"]["new_kpi_br_discount_amount"] == 101300.0
    assert res["results"]["R3_negative_breaking_and_dax_antipattern"]["blocked_correctly"] is True
    assert res["results"]["R4_negative_layout_collision_and_overflow"]["blocked_correctly"] is True
    assert res["results"]["R5_negative_silent_numerical_drift"]["blocked_correctly"] is True
    assert res["results"]["R6_full_dashboard_recreation_and_pbit_roundtrip"]["measures_count"] == 8
    assert res["results"]["R6_full_dashboard_recreation_and_pbit_roundtrip"]["visuals_count"] == 15
    assert res["results"]["R6_full_dashboard_recreation_and_pbit_roundtrip"]["pages_count"] == 2


def test_pbi_recreate_dashboard_artifacts_and_update_measure(tmp_path: Path):
    reg = _load_regression()
    copy_dir = tmp_path / "base_copy"
    shutil.copytree(PBIP_DIR, copy_dir)

    upd = reg.update_measure_in_pbip(
        copy_dir,
        measure_name="Average Ticket",
        new_expression="ROUND(DIVIDE([Net Revenue], [Completed Orders], 0), 2)",
        new_format_string="R$ #,##0.00",
        new_visual_title="Ticket Médio (Arredondado)",
    )
    assert upd["ok"] is True
    assert len(upd["visuals_updated"]) == 1

    out_dir = tmp_path / "recreated"
    rec = reg.recreate_dashboard(
        source_dir=copy_dir,
        out_dir=out_dir,
        project_name="OrdersExecutiveRebuilt",
        add_kpis=[("Discount Amount", "[Gross Revenue] - [Net Revenue]", "R$ #,##0.00")],
    )
    assert rec["ok"] is True
    assert Path(rec["pbip_zip"]).exists()
    assert Path(rec["pbit_file"]).exists()
    assert rec["measures_count"] == 7
    assert rec["visuals_count"] == 14
    assert rec["pages_count"] == 2
    assert rec["layout_issues_count"] == 0
