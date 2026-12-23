"""Testes autônomos de Reconciliação 4 Pontas (Power BI ↔ UC Metric View ↔ React ↔ HTML) e Catálogo de Governança."""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_e2e():
    spec = importlib.util.spec_from_file_location("bi_e2e_reconciliation", REPO_ROOT / "scripts" / "bi-e2e-reconciliation.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_four_way_autonomous_reconciliation_zero_diff():
    mod = _load_e2e()
    res = mod.run_four_way_reconciliation(REPO_ROOT, tolerance_pct=0.01)
    assert res["ok"] is True
    assert res["pbi_measures_count"] == 9
    assert res["uc_measures_count"] == 9
    assert res["missing_in_uc"] == []
    assert res["total_comparisons"] >= 100
    assert res["max_diff_pct"] == 0.0
    assert res["discrepancies"] == []


def test_dax_to_uc_metric_translation_and_governance_catalog():
    mod = _load_e2e()
    assert mod.translate_dax_to_uc_measure_expr("[Gross Revenue] - [Net Revenue]") == "MEASURE(`Gross Revenue`) - MEASURE(`Net Revenue`)"
    assert (
        mod.translate_dax_to_uc_measure_expr("DIVIDE([Discount Amount], [Gross Revenue], 0)")
        == "COALESCE(TRY_DIVIDE(MEASURE(`Discount Amount`), MEASURE(`Gross Revenue`)), 0)"
    )
    assert (REPO_ROOT / "docs" / "DATA-GOVERNANCE-CATALOG.json").exists()
    assert (REPO_ROOT / "docs" / "DATA-GOVERNANCE-CATALOG.md").exists()
