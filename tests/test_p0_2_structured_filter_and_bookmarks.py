"""Bloco 1 — P0.2 (TDD): Extração estruturada de filtros por escopo, separação de bookmarks, resolução de grupos e referências."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from databricks_factory.powerbi.layout_context import (
    extract_bookmarks_and_layout_metadata,
    extract_structured_filter_context,
)


def _write_legacy_archive(path: Path, layout_payload: dict | bytes) -> Path:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if isinstance(layout_payload, bytes):
            zf.writestr("Report/Layout", layout_payload)
        else:
            zf.writestr("Report/Layout", json.dumps(layout_payload).encode("utf-16-le"))
    return path


def test_p0_2_structured_filters_ignore_title_dates_and_flag_conflicts(tmp_path: Path) -> None:
    layout = {
        "id": 0,
        "filters": json.dumps([
            {
                "name": "rpt_date_filter",
                "expression": {"Column": {"Expression": {"SourceRef": {"Entity": "dim_calendar"}}, "Property": "order_date"}},
                "filter": {
                    "Where": [
                        {"Condition": {"Comparison": {"ComparisonKind": 2, "Right": {"Literal": {"Value": "datetime'2026-01-01T00:00:00'"}}}}},
                        {"Condition": {"Comparison": {"ComparisonKind": 4, "Right": {"Literal": {"Value": "datetime'2026-06-30T00:00:00'"}}}}},
                    ]
                },
            }
        ]),
        "sections": [
            {
                "name": "page_01",
                "displayName": "Relatório criado em 2020-05-15 (não é filtro!)",
                "filters": json.dumps([
                    {
                        "name": "page_date_filter",
                        "expression": {"Column": {"Expression": {"SourceRef": {"Entity": "dim_calendar"}}, "Property": "order_date"}},
                        "filter": {
                            "Where": [
                                {"Condition": {"Comparison": {"ComparisonKind": 2, "Right": {"Literal": {"Value": "datetime'2026-02-01T00:00:00'"}}}}},
                                {"Condition": {"Comparison": {"ComparisonKind": 4, "Right": {"Literal": {"Value": "datetime'2026-12-31T00:00:00'"}}}}},
                            ]
                        },
                    }
                ]),
                "visualContainers": [],
            }
        ],
    }
    p = _write_legacy_archive(tmp_path / "conflict.pbit", layout)
    with zipfile.ZipFile(p, "r") as zf:
        ctx = extract_structured_filter_context(zf)

    # A data no título da página (2020-05-15) JAMAIS pode contaminar filtros ativos
    assert "2020-05-15" not in ctx["detected_dates"]
    assert len(ctx["filters_by_scope"]["report"]) == 1
    assert len(ctx["filters_by_scope"]["page"]) == 1
    # Conflito entre filtro de relatório (Jan-Jun) e página (Fev-Dez) deve ser sinalizado!
    assert ctx["has_conflicts"] is True
    assert ctx["effective_context_proven"] is False
    assert ctx["parse_errors"] == []


def test_p0_2_corrupted_layout_records_parse_error_instead_of_swallowing(tmp_path: Path) -> None:
    p = _write_legacy_archive(tmp_path / "broken.pbit", b"not-valid-utf16-json{{{")
    with zipfile.ZipFile(p, "r") as zf:
        ctx = extract_structured_filter_context(zf)

    assert len(ctx["parse_errors"]) >= 1
    assert ctx["effective_context_proven"] is False


def test_p0_2_bookmarks_separated_from_pages_and_groups_hidden_refs_resolved(tmp_path: Path) -> None:
    layout = {
        "id": 0,
        "config": json.dumps({
            "bookmarks": [
                {"name": "bm_ranking_top5", "displayName": "Ranking Top 5"},
                {"name": "bm_ranking_bottom5", "displayName": "Ranking Bottom 5"},
            ]
        }),
        "sections": [
            {
                "name": "page_main",
                "displayName": "Painel Principal",
                "width": 1280,
                "height": 720,
                "visualContainers": [
                    {
                        "x": 100,
                        "y": 50,
                        "z": 1000,
                        "width": 600,
                        "height": 300,
                        "config": json.dumps({
                            "name": "grp_kpis",
                            "singleVisualGroup": {"displayName": "Grupo KPIs", "isHidden": False},
                        }),
                    },
                    {
                        "x": 20,
                        "y": 30,
                        "z": 2000,
                        "width": 220,
                        "height": 110,
                        "config": json.dumps({
                            "name": "card_rev",
                            "parentGroupName": "grp_kpis",
                            "singleVisual": {
                                "visualType": "cardVisual",
                                "display": {"mode": "hidden"},
                                "projections": {"Data": [{"queryRef": "fact_sales.Net Revenue"}]},
                                "objects": {
                                    "referenceLabel": [
                                        {
                                            "properties": {
                                                "value": {
                                                    "expr": {
                                                        "Measure": {
                                                            "Expression": {"SourceRef": {"Entity": "fact_sales"}},
                                                            "Property": "Net Margin %",
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                    ]
                                },
                            },
                        }),
                    },
                ],
            }
        ],
    }
    p = _write_legacy_archive(tmp_path / "bookmarks_groups.pbit", layout)
    with zipfile.ZipFile(p, "r") as zf:
        meta = extract_bookmarks_and_layout_metadata(zf)

    # Bookmarks ficam em bookmarks[], NUNCA inflando pages[]
    assert len(meta["pages"]) == 1
    assert len(meta["bookmarks"]) == 2
    assert {b["name"] for b in meta["bookmarks"]} == {"bm_ranking_top5", "bm_ranking_bottom5"}

    card = next(v for v in meta["pages"][0]["visuals"] if v["name"] == "card_rev")
    assert card["abs_x"] == 120
    assert card["abs_y"] == 80
    assert card["is_hidden"] is True
    assert "fact_sales.Net Margin %" in card["reference_fields"]
