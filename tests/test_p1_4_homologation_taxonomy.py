"""TDD tests for P1.4: Unified Anti-False-Positive Homologation Taxonomy & Coverage Matrix."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from databricks_factory.powerbi.homologation_taxonomy import (
    HomologationInput,
    HomologationState,
    build_coverage_matrix,
    classify_indicator_homologation,
)


def _load_homologator_script():
    script_path = Path(__file__).resolve().parents[1] / "scripts" / "pbi-dax-homologator.py"
    spec = importlib.util.spec_from_file_location("pbi_dax_homologator_p1_4", script_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_p1_4_never_marks_homologated_without_all_mandatory_gates():
    # 1. Translated only (not executed) -> TRANSLATED
    r_translated = classify_indicator_homologation(
        HomologationInput(
            page="Exec",
            visual_id="v1",
            measure="Net Revenue",
            translation_status="translated",
            executed_rows_persisted=False,
        )
    )
    assert r_translated.state == HomologationState.TRANSLATED
    assert "MISSING_EXECUTION_DATA" in r_translated.blocking_reasons

    # 2. Executed in Databricks, but NO Power BI Desktop reference -> EXECUTED (never HOMOLOGATED!)
    r_executed = classify_indicator_homologation(
        HomologationInput(
            page="Exec",
            visual_id="v2",
            measure="Signed Orders",
            translation_status="translated",
            executed_rows_persisted=True,
            target_value=12500.0,
            desktop_reference_value=None,
            lineage_all_confirmed=True,
        )
    )
    assert r_executed.state == HomologationState.EXECUTED
    assert "MISSING_DESKTOP_REFERENCE" in r_executed.blocking_reasons

    # 3. Both values match numerically, BUT filter context NOT equivalent -> COMPARED (never HOMOLOGATED!)
    r_ctx_mismatch = classify_indicator_homologation(
        HomologationInput(
            page="Exec",
            visual_id="v3",
            measure="Active Accounts",
            translation_status="translated",
            executed_rows_persisted=True,
            target_value=1000.0,
            desktop_reference_value=1000.0,
            filter_context_equivalent=False,
            lineage_all_confirmed=True,
        )
    )
    assert r_ctx_mismatch.state == HomologationState.COMPARED
    assert "FILTER_CONTEXT_NOT_EQUIVALENT" in r_ctx_mismatch.blocking_reasons

    # 4. Both values match, BUT lineage is inferred or result was truncated -> COMPARED (never HOMOLOGATED!)
    r_inferred = classify_indicator_homologation(
        HomologationInput(
            page="Exec",
            visual_id="v4",
            measure="Margin",
            translation_status="translated",
            executed_rows_persisted=True,
            target_value=42.0,
            desktop_reference_value=42.0,
            filter_context_equivalent=True,
            lineage_all_confirmed=False,
            truncated=True,
        )
    )
    assert r_inferred.state == HomologationState.COMPARED
    assert "LINEAGE_NOT_CONFIRMED" in r_inferred.blocking_reasons
    assert "RESULT_TRUNCATED" in r_inferred.blocking_reasons


def test_p1_4_divergent_and_true_homologated_classification():
    # Divergent under equivalent filters
    r_div = classify_indicator_homologation(
        HomologationInput(
            page="Quality",
            visual_id="v_fail",
            measure="Failed Accounts",
            translation_status="translated",
            executed_rows_persisted=True,
            target_value=645698.0,
            desktop_reference_value=1036774.0,
            filter_context_equivalent=True,
            lineage_all_confirmed=True,
            tolerance_pct=0.01,
        )
    )
    assert r_div.state == HomologationState.DIVERGENT
    assert r_div.abs_diff == 391076.0
    assert r_div.rel_diff_pct is not None and r_div.rel_diff_pct > 30.0

    # True HOMOLOGATED when every gate holds
    r_ok = classify_indicator_homologation(
        HomologationInput(
            page="Exec",
            visual_id="v_ok",
            measure="Net Revenue",
            translation_status="translated",
            executed_rows_persisted=True,
            target_value=10000.0,
            desktop_reference_value=10000.5,
            filter_context_equivalent=True,
            lineage_all_confirmed=True,
            tolerance_pct=0.01,
        )
    )
    assert r_ok.state == HomologationState.HOMOLOGATED
    assert r_ok.blocking_reasons == []


def test_p1_4_coverage_matrix_single_denominator_and_extra_kpis_separated():
    inputs = [
        HomologationInput(page="P1", visual_id="v1", measure="M1", translation_status="pending"),
        HomologationInput(page="P1", visual_id="v2", measure="M2", translation_status="translated"),
        HomologationInput(
            page="P1",
            visual_id="v3",
            measure="M3",
            translation_status="translated",
            executed_rows_persisted=True,
            target_value=100.0,
        ),
        HomologationInput(
            page="P2",
            visual_id="v4",
            measure="M4",
            translation_status="translated",
            executed_rows_persisted=True,
            target_value=200.0,
            desktop_reference_value=200.0,
            filter_context_equivalent=True,
            lineage_all_confirmed=True,
        ),
        # Extra demo KPI MUST NOT inflate the original report denominator
        HomologationInput(
            page="Demo",
            visual_id="v_extra",
            measure="Extra Composite KPI",
            translation_status="translated",
            executed_rows_persisted=True,
            target_value=50.0,
            desktop_reference_value=50.0,
            filter_context_equivalent=True,
            lineage_all_confirmed=True,
            is_additional_demo_kpi=True,
        ),
    ]
    matrix = build_coverage_matrix(inputs)
    assert matrix["total_original_items"] == 4
    assert sum(matrix["counts_by_state"].values()) == matrix["total_original_items"]
    assert matrix["counts_by_state"]["PENDING"] == 1
    assert matrix["counts_by_state"]["TRANSLATED"] == 1
    assert matrix["counts_by_state"]["EXECUTED"] == 1
    assert matrix["counts_by_state"]["HOMOLOGATED"] == 1
    assert matrix["homologation_pct"] == 25.0
    assert len(matrix["additional_demo_kpis"]) == 1
    assert matrix["additional_demo_kpis"][0]["measure"] == "Extra Composite KPI"


def test_p1_4_pbi_dax_homologator_compare_emits_taxonomy_matrix():
    mod = _load_homologator_script()
    origin = {
        "filter_context": {"date_start": "2026-01-01", "date_end": "2026-11-11", "country": "ALL"},
        "rows": [{"country_code": "BR", "Net Revenue": 1000.0}],
    }
    target_ok = {
        "filter_context": {"date_start": "2026-01-01", "date_end": "2026-11-11", "country": "ALL"},
        "rows": [{"country_code": "BR", "Net Revenue": 1000.0}],
    }
    res_ok = mod.compare_origin_and_target(origin, target_ok)
    assert res_ok["ok"] is True
    assert res_ok["taxonomy_matrix"]["counts_by_state"]["HOMOLOGATED"] == 1

    target_mismatch_ctx = {
        "filter_context": {"date_start": None, "date_end": None, "country": "ALL"},
        "rows": [{"country_code": "BR", "Net Revenue": 1000.0}],
    }
    res_mismatch = mod.compare_origin_and_target(origin, target_mismatch_ctx)
    assert res_mismatch["ok"] is False
    assert res_mismatch["taxonomy_matrix"]["counts_by_state"]["HOMOLOGATED"] == 0
