"""Testes do Motor de Assessment Power BI conectado à Ontologia, Portfólio Keep/Retire e Auto-Fix Aprovado."""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_assess():
    spec = importlib.util.spec_from_file_location("pbi_assessment", REPO_ROOT / "scripts" / "pbi-assessment.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_assessment_protects_active_dependency_on_baseline():
    mod = _load_assess()
    res = mod.run_assessment(REPO_ROOT, REPO_ROOT / "bi" / "orders_executive")
    assert res["ok"] is True
    by_name = {k["measure"]: k for k in res["kpi_portfolio"]}
    # Gross Revenue tem 0 visuais diretos no baseline, mas é dependência de Net Margin % -> KEEP_DEPENDENCY (nunca RETIRE)
    assert by_name["Gross Revenue"]["recommendation"] == "KEEP_DEPENDENCY"
    assert "Net Margin %" in by_name["Gross Revenue"]["downstream_measures"]


def test_assessment_rebuilt_pbip_is_clean_and_ontology_linked():
    mod = _load_assess()
    res = mod.run_assessment(REPO_ROOT, REPO_ROOT / "bi" / "orders_executive_rebuilt")
    assert res["ok"] is True
    assert res["summary"]["measures_total"] == 9
    assert res["summary"]["keep"] == 9
    assert res["summary"]["retire_candidates"] == 0
    assert res["summary"]["auto_fixable_count"] == 0
    assert all(k["in_ontology"] and k["in_uc_metric_view"] for k in res["kpi_portfolio"])


def test_assessment_closed_loop_detects_fixes_and_keeps_zero_drift():
    mod = _load_assess()
    res = mod.run_closed_loop_demo(REPO_ROOT)
    assert res["ok"] is True
    assert res["applied_count"] == 3
    assert res["remaining_auto_fixable_issues"] == 0
    assert res["regression_after_apply"]["numeric_diffs_count"] == 0
    assert res["regression_after_apply"]["regressions_count"] == 0
