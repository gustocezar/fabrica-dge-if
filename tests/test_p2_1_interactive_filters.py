"""TDD tests for P2.1: Combinable Multi-Slicer State & Editable Date Ranges."""

from __future__ import annotations

from datetime import date

import pytest

from databricks_factory.powerbi.interactive_filters import (
    DateRangeFilter,
    InteractiveFilterState,
    SlicerDefinition,
    filter_dataset_rows,
    render_interactive_filter_bar_html,
    render_interactive_filter_bar_tsx,
)


def _sample_rows() -> list[dict]:
    return [
        {"order_date": "2026-01-10", "region": "NORTH", "channel": "WEB", "amount": 100.0},
        {"order_date": "2026-02-15", "region": "NORTH", "channel": "STORE", "amount": 200.0},
        {"order_date": "2026-03-20", "region": "SOUTH", "channel": "WEB", "amount": 300.0},
        {"order_date": "2026-12-05", "region": "NORTH", "channel": "WEB", "amount": 400.0},
    ]


def test_p2_1_multiple_slicers_combine_simultaneously_without_wiping_previous():
    state = InteractiveFilterState(
        slicers=[
            SlicerDefinition(slicer_id="s_region", field="region", label="Region", options=["NORTH", "SOUTH"]),
            SlicerDefinition(slicer_id="s_channel", field="channel", label="Channel", options=["WEB", "STORE"]),
        ],
        date_filter=DateRangeFilter(
            field="order_date",
            initial_start=date(2026, 1, 1),
            initial_end=date(2026, 11, 11),
        ),
    )

    state.apply_slicer_selection("s_region", ["NORTH"])
    state.apply_slicer_selection("s_channel", ["WEB"])

    # BOTH slicers MUST remain active simultaneously
    assert state.active_slicers["s_region"] == ["NORTH"]
    assert state.active_slicers["s_channel"] == ["WEB"]

    filtered = filter_dataset_rows(_sample_rows(), state)
    assert len(filtered) == 1
    assert filtered[0]["amount"] == 100.0


def test_p2_1_editable_date_range_preserves_initial_default_and_blocks_inverted():
    state = InteractiveFilterState(
        slicers=[SlicerDefinition(slicer_id="s_region", field="region", label="Region", options=["NORTH", "SOUTH"])],
        date_filter=DateRangeFilter(
            field="order_date",
            initial_start=date(2026, 1, 1),
            initial_end=date(2026, 11, 11),
        ),
    )
    assert len(filter_dataset_rows(_sample_rows(), state)) == 3

    # Edit date range to include December
    state.update_date_range(date(2026, 1, 1), date(2026, 12, 31))
    assert state.date_filter.current_end == date(2026, 12, 31)
    assert state.date_filter.initial_end == date(2026, 11, 11)
    assert len(filter_dataset_rows(_sample_rows(), state)) == 4

    # Inverted range rejected
    with pytest.raises(ValueError, match="start"):
        state.update_date_range(date(2026, 12, 31), date(2026, 1, 1))

    # Reset restores initial defaults
    state.reset_to_initial()
    assert state.date_filter.current_start == date(2026, 1, 1)
    assert state.date_filter.current_end == date(2026, 11, 11)
    assert state.active_slicers == {}


def test_p2_1_html_and_tsx_emit_combinable_slicers_and_editable_date_inputs():
    state = InteractiveFilterState(
        slicers=[
            SlicerDefinition(slicer_id="s_region", field="region", label="Região", options=["NORTH", "SOUTH"]),
            SlicerDefinition(slicer_id="s_channel", field="channel", label="Canal", options=["WEB", "STORE"]),
        ],
        date_filter=DateRangeFilter(
            field="order_date",
            initial_start=date(2026, 1, 1),
            initial_end=date(2026, 11, 11),
        ),
    )
    html_snippet = render_interactive_filter_bar_html(state)
    assert 'type="date"' in html_snippet
    assert 'value="2026-01-01"' in html_snippet
    assert 'value="2026-11-11"' in html_snippet
    assert "selectedSlicers" in html_snippet
    assert "Um filtro por vez" not in html_snippet

    tsx_snippet = render_interactive_filter_bar_tsx(state)
    assert 'type="date"' in tsx_snippet
    assert "setSelectedSlicers" in tsx_snippet
    assert "resetFilters" in tsx_snippet
    assert "Um filtro por vez" not in tsx_snippet
