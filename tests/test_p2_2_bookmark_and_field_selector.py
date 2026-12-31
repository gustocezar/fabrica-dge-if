"""TDD tests for P2.2: Bookmark State Controller & Dynamic Field Parameter Selector."""

from __future__ import annotations

from databricks_factory.powerbi.bookmark_controller import (
    BookmarkDefinition,
    FieldParameterOption,
    FieldParameterSpec,
    PageStateController,
    VisualVisibilitySpec,
    render_bookmark_controls_html,
    render_bookmark_controls_tsx,
)


def _sample_controller() -> PageStateController:
    return PageStateController(
        pages=["Overview", "Details"],
        active_page="Overview",
        visuals=[
            VisualVisibilitySpec(visual_id="vis_kpi_main", page="Overview", is_hidden=False, visibility_proven=True),
            VisualVisibilitySpec(visual_id="vis_rank_by_region", page="Overview", is_hidden=False, visibility_proven=True),
            VisualVisibilitySpec(visual_id="vis_rank_by_product", page="Overview", is_hidden=True, visibility_proven=True),
            VisualVisibilitySpec(visual_id="vis_hidden_unproven", page="Overview", is_hidden=True, visibility_proven=False),
        ],
        bookmarks=[
            BookmarkDefinition(
                bookmark_id="bm_region",
                display_name="Ranking por Região",
                target_page="Overview",
                show_visual_ids=["vis_rank_by_region"],
                hide_visual_ids=["vis_rank_by_product"],
            ),
            BookmarkDefinition(
                bookmark_id="bm_product",
                display_name="Ranking por Produto",
                target_page="Overview",
                show_visual_ids=["vis_rank_by_product"],
                hide_visual_ids=["vis_rank_by_region"],
            ),
        ],
        field_parameters=[
            FieldParameterSpec(
                param_id="fp_metric_selector",
                label="Métrica Dinâmica",
                bound_visual_ids=["vis_kpi_main"],
                options=[
                    FieldParameterOption(key="net_rev", label="Receita Líquida", field_ref="fact_sales.net_amount"),
                    FieldParameterOption(key="orders_cnt", label="Pedidos Concluídos", field_ref="fact_sales.order_id"),
                ],
                default_key="net_rev",
            )
        ],
    )


def test_p2_2_bookmarks_toggle_visual_visibility_without_inflating_page_count():
    ctrl = _sample_controller()
    assert len(ctrl.pages) == 2  # Never inflated to 4!

    snap_before = ctrl.snapshot()
    assert "vis_rank_by_region" in snap_before["visible_visual_ids"]
    assert "vis_rank_by_product" in snap_before["hidden_visual_ids"]
    assert "vis_hidden_unproven" in snap_before["unproven_hidden_visual_ids"]

    snap_after = ctrl.activate_bookmark("bm_product")
    assert len(ctrl.pages) == 2
    assert snap_after["active_bookmark"] == "bm_product"
    assert "vis_rank_by_product" in snap_after["visible_visual_ids"]
    assert "vis_rank_by_region" in snap_after["hidden_visual_ids"]
    # Unproven hidden visual stays safely hidden and flagged
    assert "vis_hidden_unproven" in snap_after["hidden_visual_ids"]
    assert "vis_hidden_unproven" in snap_after["unproven_hidden_visual_ids"]


def test_p2_2_dynamic_field_parameter_switches_bound_visual_field():
    ctrl = _sample_controller()
    assert ctrl.get_active_field("fp_metric_selector").field_ref == "fact_sales.net_amount"

    selected = ctrl.select_field_parameter("fp_metric_selector", "orders_cnt")
    assert selected.field_ref == "fact_sales.order_id"
    snap = ctrl.snapshot()
    assert snap["resolved_visual_fields"]["vis_kpi_main"] == "fact_sales.order_id"


def test_p2_2_renderers_emit_state_controls_not_fake_pages():
    ctrl = _sample_controller()
    html_out = render_bookmark_controls_html(ctrl)
    assert 'data-control-kind="bookmark-state"' in html_out
    assert "Ranking por Produto" in html_out
    assert "Métrica Dinâmica" in html_out
    assert "bm_product" in html_out

    tsx_out = render_bookmark_controls_tsx(ctrl)
    assert "activeBookmark" in tsx_out
    assert "selectedFieldParams" in tsx_out
    assert "Ranking por Região" in tsx_out
