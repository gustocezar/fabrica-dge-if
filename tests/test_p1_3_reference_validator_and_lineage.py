"""TDD tests for P1.3: Report-to-Model Reference Validator & Typed Lineage Graph."""

from __future__ import annotations

from databricks_factory.powerbi.dax_translator import SemanticModel, TableSchema
from databricks_factory.powerbi.lineage_validator import (
    ReportReference,
    SourceOriginMapping,
    build_typed_lineage_graph,
    validate_report_references,
)


def _sample_model() -> SemanticModel:
    return SemanticModel(
        tables={
            "fact_orders": TableSchema(
                name="fact_orders",
                kind="physical_table",
                columns=["order_id", "branch_id", "net_amount", "order_date"],
                measures={
                    "Net Revenue": (
                        "VAR _ActiveSet = FILTER(VALUES(dim_branch[branch_id]), dim_branch[region_code] = \"BR\")\n"
                        "RETURN SUM(fact_orders[net_amount])"
                    ),
                },
            ),
            "dim_branch": TableSchema(
                name="dim_branch",
                kind="physical_table",
                columns=["branch_id", "nm_sales_point", "region_code"],
            ),
            "calc_calendar": TableSchema(
                name="calc_calendar",
                kind="calculated_table",
                columns=["cal_date", "year_num"],
            ),
            "manual_targets": TableSchema(
                name="manual_targets",
                kind="manual_table",
                columns=["region_code", "target_amount"],
            ),
        },
        relationships=[],
    )


def test_p1_3_missing_column_blocked_without_fuzzy_auto_substitution():
    model = _sample_model()
    # Report references dim_branch[sales_point] while model only has dim_branch[nm_sales_point]
    refs = [
        ReportReference(
            page="Overview",
            visual_id="slicer_sales_point",
            visual_type="slicer",
            table="dim_branch",
            field="sales_point",
            kind="column",
        ),
        ReportReference(
            page="Overview",
            visual_id="card_rev",
            visual_type="card",
            table="fact_orders",
            field="Net Revenue",
            kind="measure",
        ),
    ]
    res = validate_report_references(refs, model)
    assert res.ok is False
    assert len(res.issues) == 1
    issue = res.issues[0]
    assert issue.code == "MISSING_COLUMN"
    assert issue.page == "Overview"
    assert issue.visual_id == "slicer_sales_point"
    assert issue.table == "dim_branch"
    assert issue.field == "sales_point"
    # Never auto-substitutes into executable_mappings!
    assert ("dim_branch", "sales_point") not in res.executable_mappings
    assert ("dim_branch", "nm_sales_point") not in res.executable_mappings
    # Valid measure reference IS confirmed
    assert ("fact_orders", "Net Revenue") in res.executable_mappings


def test_p1_3_virtual_table_var_in_measure_never_triggers_missing_table():
    model = _sample_model()
    refs = [
        ReportReference(
            page="Overview",
            visual_id="card_rev",
            visual_type="card",
            table="fact_orders",
            field="Net Revenue",
            kind="measure",
        ),
    ]
    res = validate_report_references(refs, model)
    assert res.ok is True
    assert res.issues == []


def test_p1_3_typed_lineage_separates_confirmed_inferred_unknown_and_blocks_homologation():
    model = _sample_model()
    refs = [
        ReportReference(
            page="Executive",
            visual_id="vis_net_rev",
            visual_type="card",
            table="fact_orders",
            field="Net Revenue",
            kind="measure",
        ),
        ReportReference(
            page="Executive",
            visual_id="vis_calendar_filter",
            visual_type="slicer",
            table="calc_calendar",
            field="cal_date",
            kind="column",
        ),
        ReportReference(
            page="Executive",
            visual_id="vis_manual_target",
            visual_type="card",
            table="manual_targets",
            field="target_amount",
            kind="column",
        ),
    ]
    uc_mappings = {
        "fact_orders": SourceOriginMapping(
            table="fact_orders",
            origin_kind="databricks_uc",
            source_identifier="main.gold.fact_orders",
            confidence_state="confirmed",
        ),
        "dim_branch": SourceOriginMapping(
            table="dim_branch",
            origin_kind="databricks_uc",
            source_identifier="main.gold.dim_branch",
            confidence_state="inferred",
        ),
    }

    graph = build_typed_lineage_graph(refs, model, uc_mappings)

    # vis_net_rev touches fact_orders (confirmed) AND dim_branch (inferred inside VAR) -> cannot homologate!
    v_rev = graph.visuals["vis_net_rev"]
    assert v_rev.can_homologate is False
    assert "inferred" in v_rev.confidence_states_present
    assert any(e.confidence_state == "confirmed" and e.target == "main.gold.fact_orders" for e in graph.edges)
    assert any(e.confidence_state == "inferred" and e.target == "main.gold.dim_branch" for e in graph.edges)

    # Calculated and manual tables explicitly tagged outside Databricks UC
    assert graph.table_origins["calc_calendar"].origin_kind == "calculated_dax"
    assert graph.table_origins["manual_targets"].origin_kind == "manual_enter_data"
    assert graph.visuals["vis_manual_target"].can_homologate is False

    # Now confirm dim_branch -> vis_net_rev becomes 100% confirmed and homologatable
    uc_mappings["dim_branch"] = SourceOriginMapping(
        table="dim_branch",
        origin_kind="databricks_uc",
        source_identifier="main.gold.dim_branch",
        confidence_state="confirmed",
    )
    graph_confirmed = build_typed_lineage_graph(refs, model, uc_mappings)
    assert graph_confirmed.visuals["vis_net_rev"].can_homologate is True
    assert graph_confirmed.visuals["vis_net_rev"].confidence_states_present == {"confirmed"}
