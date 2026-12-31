"""TDD tests for P2.3: Hierarchical Matrix Subtotals, >50k Pagination Guard & dados.json Readiness."""

from __future__ import annotations

import json
from pathlib import Path

from databricks_factory.powerbi.matrix_pagination import (
    build_hierarchical_matrix,
    evaluate_data_readiness,
    paginate_dataset,
    render_matrix_html,
)


def _sample_matrix_rows() -> list[dict]:
    return [
        {"region": "NORTH", "branch": "B1", "revenue": 100.0, "orders": 2},
        {"region": "NORTH", "branch": "B2", "revenue": 150.0, "orders": 3},
        {"region": "SOUTH", "branch": "B3", "revenue": 250.0, "orders": 5},
    ]


def test_p2_3_hierarchical_matrix_subtotals_and_expand_collapse_preserve_totals():
    rows = _sample_matrix_rows()

    # All collapsed (only level 0 nodes visible)
    collapsed = build_hierarchical_matrix(rows, hierarchy_cols=["region", "branch"], value_cols=["revenue", "orders"], expanded_keys=set())
    assert collapsed["grand_total"] == {"revenue": 500.0, "orders": 10.0}
    visible_collapsed = collapsed["visible_rows"]
    assert len(visible_collapsed) == 2
    north_row = next(r for r in visible_collapsed if r["label"] == "NORTH")
    assert north_row["is_subtotal"] is True
    assert north_row["values"] == {"revenue": 250.0, "orders": 5.0}
    assert north_row["expanded"] is False

    # Expand only NORTH -> NORTH + B1 + B2 + SOUTH (4 visible rows), grand total still 500
    expanded = build_hierarchical_matrix(rows, hierarchy_cols=["region", "branch"], value_cols=["revenue", "orders"], expanded_keys={"NORTH"})
    assert expanded["grand_total"] == {"revenue": 500.0, "orders": 10.0}
    labels = [r["label"] for r in expanded["visible_rows"]]
    assert labels == ["NORTH", "B1", "B2", "SOUTH"]


def test_p2_3_pagination_flags_over_50k_without_silent_truncation():
    sample_rows = [{"id": i, "val": i * 1.5} for i in range(1, 101)]
    res = paginate_dataset(sample_rows, page=2, page_size=25, total_available_rows=62_500, hard_limit=50_000)
    assert len(res["rows"]) == 25
    assert res["rows"][0]["id"] == 26
    assert res["page"] == 2
    assert res["total_pages"] == 2500
    assert res["exceeds_html_limit"] is True
    assert res["requires_server_pagination"] is True
    assert res["truncated_silently"] is False
    assert res["blocked_rows_count"] == 12_500


def test_p2_3_missing_or_empty_dados_json_renders_honest_non_homologated_banner(tmp_path: Path):
    missing_path = tmp_path / "dados.json"
    readiness_missing = evaluate_data_readiness(missing_path)
    assert readiness_missing["has_consulted_data"] is False
    assert readiness_missing["status"] == "NO_CONSULTED_DATA"

    html_missing = render_matrix_html(
        build_hierarchical_matrix([], hierarchy_cols=["region"], value_cols=["revenue"]),
        data_readiness=readiness_missing,
    )
    assert "Sem dados consultados no Databricks" in html_missing
    assert "não homologado" in html_missing

    # Valid populated dados.json
    valid_path = tmp_path / "dados_ok.json"
    valid_path.write_text(json.dumps({"rows": _sample_matrix_rows()}), encoding="utf-8")
    readiness_ok = evaluate_data_readiness(valid_path)
    assert readiness_ok["has_consulted_data"] is True
    assert readiness_ok["rows_count"] == 3
    html_ok = render_matrix_html(
        build_hierarchical_matrix(_sample_matrix_rows(), hierarchy_cols=["region", "branch"], value_cols=["revenue", "orders"]),
        data_readiness=readiness_ok,
    )
    assert "Total Geral" in html_ok
    assert "500.00" in html_ok
