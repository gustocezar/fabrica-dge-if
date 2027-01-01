"""TDD tests for P1.1: Multi-table DAX Semantic Translator & Relationship Diagnostics."""

from __future__ import annotations

from databricks_factory.powerbi.dax_translator import (
    MeasureFilter,
    Relationship,
    SemanticModel,
    TableSchema,
    TopNSpec,
    VisualContext,
    translate_dax_measure,
)


def _base_star_model() -> SemanticModel:
    return SemanticModel(
        tables={
            "fact_sales": TableSchema(
                name="fact_sales",
                kind="physical_table",
                columns=["order_id", "branch_id", "product_id", "order_date_id", "delivery_date_id", "net_amount", "status"],
            ),
            "dim_branch": TableSchema(
                name="dim_branch",
                kind="physical_table",
                columns=["branch_id", "branch_name", "region_code", "city"],
            ),
            "dim_date": TableSchema(
                name="dim_date",
                kind="physical_table",
                columns=["date_id", "cal_date", "year_num", "month_num"],
            ),
            "dim_segment": TableSchema(
                name="dim_segment",
                kind="physical_table",
                columns=["segment_id", "region_code", "tier"],
            ),
            "param_ranking": TableSchema(
                name="param_ranking",
                kind="parameter_table",
                columns=["top_k"],
            ),
        },
        relationships=[
            Relationship(
                from_table="fact_sales",
                from_column="branch_id",
                to_table="dim_branch",
                to_column="branch_id",
                is_active=True,
                cardinality="many_to_one",
                cross_filtering="one_direction",
            ),
            Relationship(
                from_table="fact_sales",
                from_column="order_date_id",
                to_table="dim_date",
                to_column="date_id",
                is_active=True,
                cardinality="many_to_one",
                cross_filtering="one_direction",
            ),
            Relationship(
                from_table="fact_sales",
                from_column="delivery_date_id",
                to_table="dim_date",
                to_column="date_id",
                is_active=False,
                cardinality="many_to_one",
                cross_filtering="one_direction",
            ),
        ],
    )


def test_p1_1_var_virtual_table_not_confused_with_missing_physical_table():
    model = _base_star_model()
    dax = """
    VAR _MinThreshold = 100
    VAR _FilteredBranches = FILTER(VALUES(dim_branch[branch_id]), dim_branch[region_code] = "NORTH")
    RETURN
    CALCULATE(
        SUM(fact_sales[net_amount]),
        fact_sales[net_amount] >= _MinThreshold
    )
    """
    res = translate_dax_measure("High Value Sales", dax, model)
    assert res.resolved_symbols["_MinThreshold"] == "local_var"
    assert res.resolved_symbols["_FilteredBranches"] == "virtual_table_var"
    assert not any(d.code == "MISSING_TABLE" for d in res.diagnostics)
    assert res.translation_status == "translated"
    assert res.sql is not None
    assert "SUM(`fact_sales`.`net_amount`)" in res.sql
    assert "100" in res.sql


def test_p1_1_single_direction_relationship_never_emits_false_bidirectional_diagnostic():
    model = _base_star_model()
    ctx = VisualContext(
        visual_id="vis_branch_sales",
        visual_type="clusteredBarChart",
        group_by_columns=["dim_branch.branch_name"],
    )
    res = translate_dax_measure("Net Sales", "SUM(fact_sales[net_amount])", model, visual_context=ctx)
    assert res.translation_status == "translated"
    assert not any("BIDIRECTIONAL" in d.code for d in res.diagnostics)
    assert res.sql is not None
    assert "JOIN `dim_branch` ON `fact_sales`.`branch_id` = `dim_branch`.`branch_id`" in res.sql
    assert "GROUP BY `dim_branch`.`branch_name`" in res.sql


def test_p1_1_many_to_many_relationship_blocked_without_silent_approximation():
    model = _base_star_model()
    model.tables["dim_product"] = TableSchema(
        name="dim_product",
        kind="physical_table",
        columns=["product_id", "product_group"],
    )
    model.relationships.append(
        Relationship(
            from_table="fact_sales",
            from_column="product_id",
            to_table="dim_product",
            to_column="product_id",
            is_active=True,
            cardinality="many_to_many",
            cross_filtering="both_directions",
        )
    )
    ctx = VisualContext(
        visual_id="vis_product_m2m",
        visual_type="table",
        group_by_columns=["dim_product.product_group"],
    )
    res = translate_dax_measure("Net Sales", "SUM(fact_sales[net_amount])", model, visual_context=ctx)
    assert res.translation_status == "pending"
    assert res.sql is None
    assert any(d.code == "MANY_TO_MANY_BLOCKED" for d in res.diagnostics)


def test_p1_1_true_bidirectional_relationship_flagged_as_pending():
    model = _base_star_model()
    model.relationships[0] = Relationship(
        from_table="fact_sales",
        from_column="branch_id",
        to_table="dim_branch",
        to_column="branch_id",
        is_active=True,
        cardinality="many_to_one",
        cross_filtering="both_directions",
    )
    ctx = VisualContext(
        visual_id="vis_bidir",
        visual_type="table",
        group_by_columns=["dim_branch.branch_name"],
    )
    res = translate_dax_measure("Net Sales", "CALCULATE(SUM(fact_sales[net_amount]), ALLCROSSFILTERED(dim_branch))", model, visual_context=ctx)
    assert res.translation_status == "pending"
    assert res.sql is None
    assert any(d.code == "BIDIRECTIONAL_AMBIGUOUS" for d in res.diagnostics)


def test_p1_1_userelationship_activates_inactive_join_and_blocks_missing_relation():
    model = _base_star_model()
    ctx = VisualContext(
        visual_id="vis_delivery_year",
        visual_type="lineChart",
        group_by_columns=["dim_date.year_num"],
    )
    dax_ok = "CALCULATE(SUM(fact_sales[net_amount]), USERELATIONSHIP(fact_sales[delivery_date_id], dim_date[date_id]))"
    res_ok = translate_dax_measure("Delivered Sales", dax_ok, model, visual_context=ctx)
    assert res_ok.translation_status == "translated"
    assert res_ok.sql is not None
    assert "JOIN `dim_date` ON `fact_sales`.`delivery_date_id` = `dim_date`.`date_id`" in res_ok.sql
    assert "`fact_sales`.`order_date_id` = `dim_date`.`date_id`" not in res_ok.sql

    dax_missing = "CALCULATE(SUM(fact_sales[net_amount]), USERELATIONSHIP(fact_sales[status], dim_date[date_id]))"
    res_missing = translate_dax_measure("Bad Delivered Sales", dax_missing, model, visual_context=ctx)
    assert res_missing.translation_status == "pending"
    assert res_missing.sql is None
    assert any(d.code == "INACTIVE_RELATIONSHIP_NOT_FOUND" for d in res_missing.diagnostics)


def test_p1_1_treatas_single_column_translates_and_multicolumn_blocks():
    model = _base_star_model()
    # Dynamic TREATAS(VALUES(...)) depends on visual/slicer context -> must be pending (no unfiltered SELECT DISTINCT)
    dax_values = "CALCULATE(SUM(fact_sales[net_amount]), TREATAS(VALUES(dim_segment[region_code]), dim_branch[region_code]))"
    res_values = translate_dax_measure("Segment Sales", dax_values, model)
    assert res_values.translation_status == "pending"
    assert res_values.sql is None
    assert any(d.code == "TREATAS_VISUAL_FILTER_CONTEXT_PENDING" for d in res_values.diagnostics)

    # Static literal set in TREATAS is context-independent -> translates safely
    dax_static = 'CALCULATE(SUM(fact_sales[net_amount]), TREATAS({"NORTH", "SOUTH"}, dim_branch[region_code]))'
    res_static = translate_dax_measure("Static Region Sales", dax_static, model)
    assert res_static.translation_status == "translated"
    assert res_static.sql is not None
    assert "`dim_branch`.`region_code` IN ('NORTH', 'SOUTH')" in res_static.sql

    dax_multi = "CALCULATE(SUM(fact_sales[net_amount]), TREATAS(SUMMARIZE(dim_segment, dim_segment[region_code], dim_segment[tier]), dim_branch[region_code], dim_branch[city]))"
    res_multi = translate_dax_measure("Multi Treatas Sales", dax_multi, model)
    assert res_multi.translation_status == "pending"
    assert res_multi.sql is None
    assert any(d.code == "TREATAS_MULTICOLUMN_UNSUPPORTED" for d in res_multi.diagnostics)


def test_p1_1_isinscope_selectedvalue_and_zero_safe_divide():
    model = _base_star_model()
    ctx = VisualContext(
        visual_id="vis_hierarchy",
        visual_type="matrix",
        group_by_columns=["dim_branch.region_code"],
    )
    dax_scope = 'IF(ISINSCOPE(dim_branch[city]), SELECTEDVALUE(dim_branch[city], "N/A"), SELECTEDVALUE(dim_branch[region_code], "All"))'
    res_scope = translate_dax_measure("Active Level Label", dax_scope, model, visual_context=ctx)
    assert res_scope.translation_status == "translated"
    assert res_scope.sql is not None
    assert "COALESCE(CASE WHEN COUNT(DISTINCT `dim_branch`.`region_code`) = 1 THEN MAX(`dim_branch`.`region_code`) END, 'All')" in res_scope.sql
    assert "`dim_branch`.`city`" not in res_scope.sql

    dax_div = "DIVIDE(SUM(fact_sales[net_amount]), COUNTROWS(fact_sales), 0)"
    res_div = translate_dax_measure("Avg Ticket", dax_div, model, visual_context=ctx)
    assert res_div.translation_status == "translated"
    assert res_div.sql is not None
    assert "NULLIF(COUNT(*), 0)" in res_div.sql


def test_p1_1_post_aggregation_measure_filter_top_n_and_trim_not_in():
    model = _base_star_model()
    ctx = VisualContext(
        visual_id="vis_top5_branches",
        visual_type="barChart",
        group_by_columns=["dim_branch.branch_name"],
        measure_filters=[MeasureFilter(measure_name="Net Sales", operator=">", value=500.0)],
        top_n=TopNSpec(limit=5, order_by_measure="Net Sales", direction="DESC", include_ties=True),
    )
    dax = 'CALCULATE(SUM(fact_sales[net_amount]), TRIM(fact_sales[status]) = "COMPLETED", NOT fact_sales[status] IN {"CANCELLED", "VOID"})'
    res = translate_dax_measure("Net Sales", dax, model, visual_context=ctx)
    assert res.translation_status == "translated"
    assert res.sql is not None
    assert "TRIM(`fact_sales`.`status`) = 'COMPLETED'" in res.sql
    assert "`fact_sales`.`status` NOT IN ('CANCELLED', 'VOID')" in res.sql
    # Post-aggregation filter MUST appear after aggregation (outer WHERE or HAVING), never dropped
    assert "`metric_value` > 500.0" in res.sql
    assert "DENSE_RANK() OVER (ORDER BY `metric_value` DESC) <= 5" in res.sql


def test_p1_1_unaggregated_funnel_and_complex_row_iterator_blocked_as_pending():
    model = _base_star_model()
    ctx_funnel = VisualContext(
        visual_id="vis_funnel",
        visual_type="funnel",
        unaggregated_columns=["fact_sales.status"],
    )
    res_funnel = translate_dax_measure("Funnel Step", "SUM(fact_sales[net_amount])", model, visual_context=ctx_funnel)
    assert res_funnel.translation_status == "pending"
    assert res_funnel.sql is None
    assert any(d.code == "UNAGGREGATED_FUNNEL_BLOCKED" for d in res_funnel.diagnostics)

    dax_iter = "SUMX(FILTER(fact_sales, fact_sales[net_amount] > [Avg Ticket]), fact_sales[net_amount] * 1.1)"
    res_iter = translate_dax_measure("Complex Iter", dax_iter, model)
    assert res_iter.translation_status == "pending"
    assert res_iter.sql is None
    assert any(d.code == "UNSUPPORTED_ROW_ITERATOR" for d in res_iter.diagnostics)
