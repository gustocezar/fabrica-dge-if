"""Hierarchical Matrix Subtotals, >50k Pagination Guard & dados.json Readiness (P2.3).

Addresses field UI and data honesty issues:
  - Computes exact per-level subtotals and grand totals for hierarchical matrix visuals,
    supporting dynamic expand/collapse by path without losing child sums.
  - Paginates large result sets explicitly and flags >50,000-row datasets with
    `exceeds_html_limit=True`, `requires_server_pagination=True`, and `truncated_silently=False`.
  - Checks `dados.json` presence/content before rendering HTML tables so prototypes without
    consulted Databricks results always display an explicit non-homologated warning banner.
"""

from __future__ import annotations

import html
import json
import math
from pathlib import Path
from typing import Any


def _sum_values(rows: list[dict[str, Any]], value_cols: list[str]) -> dict[str, float]:
    totals = {col: 0.0 for col in value_cols}
    for row in rows:
        for col in value_cols:
            raw = row.get(col, 0.0)
            if isinstance(raw, (int, float)) and math.isfinite(float(raw)):
                totals[col] += float(raw)
    return {col: round(val, 6) for col, val in totals.items()}


def _build_level_rows(
    rows: list[dict[str, Any]],
    hierarchy_cols: list[str],
    value_cols: list[str],
    expanded_keys: set[str] | None,
    level: int = 0,
    prefix: str = "",
) -> list[dict[str, Any]]:
    if not rows or level >= len(hierarchy_cols):
        return []

    col = hierarchy_cols[level]
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        key_val = str(row.get(col, "(Em branco)"))
        groups.setdefault(key_val, []).append(row)

    has_children = level + 1 < len(hierarchy_cols)
    out: list[dict[str, Any]] = []
    for label in sorted(groups.keys()):
        node_key = f"{prefix}/{label}" if prefix else label
        sub_rows = groups[label]
        is_expanded = True if expanded_keys is None else (node_key in expanded_keys)
        out.append(
            {
                "node_key": node_key,
                "level": level,
                "column": col,
                "label": label,
                "is_subtotal": has_children,
                "expanded": is_expanded if has_children else False,
                "values": _sum_values(sub_rows, value_cols),
            }
        )
        if has_children and is_expanded:
            out.extend(
                _build_level_rows(
                    sub_rows,
                    hierarchy_cols,
                    value_cols,
                    expanded_keys,
                    level=level + 1,
                    prefix=node_key,
                )
            )
    return out


def build_hierarchical_matrix(
    rows: list[dict[str, Any]],
    hierarchy_cols: list[str],
    value_cols: list[str],
    expanded_keys: set[str] | None = None,
) -> dict[str, Any]:
    """Build hierarchical matrix rows with per-level subtotals and invariant grand total."""
    visible_rows = _build_level_rows(rows, hierarchy_cols, value_cols, expanded_keys)
    grand_total = _sum_values(rows, value_cols)
    return {
        "hierarchy_cols": list(hierarchy_cols),
        "value_cols": list(value_cols),
        "visible_rows": visible_rows,
        "grand_total": grand_total,
        "source_row_count": len(rows),
    }


def paginate_dataset(
    rows: list[dict[str, Any]],
    *,
    page: int = 1,
    page_size: int = 500,
    total_available_rows: int | None = None,
    hard_limit: int = 50_000,
) -> dict[str, Any]:
    """Paginate rows explicitly without silent truncation above `hard_limit`."""
    if page < 1:
        raise ValueError("page must be >= 1")
    if page_size < 1:
        raise ValueError("page_size must be >= 1")

    total = max(len(rows), int(total_available_rows)) if total_available_rows is not None else len(rows)
    total_pages = max(1, math.ceil(total / page_size))
    start = (page - 1) * page_size
    end = start + page_size
    page_rows = rows[start:end]

    exceeds_limit = total > hard_limit
    blocked_rows = max(0, total - hard_limit) if exceeds_limit else 0

    return {
        "page": page,
        "page_size": page_size,
        "total_rows": total,
        "total_pages": total_pages,
        "rows": page_rows,
        "hard_limit": hard_limit,
        "exceeds_html_limit": exceeds_limit,
        "requires_server_pagination": exceeds_limit,
        "truncated_silently": False,
        "blocked_rows_count": blocked_rows,
    }


def evaluate_data_readiness(dados_json_path: str | Path) -> dict[str, Any]:
    """Verify whether `dados.json` exists and contains executed rows from Databricks."""
    path = Path(dados_json_path)
    if not path.exists():
        return {
            "has_consulted_data": False,
            "status": "NO_CONSULTED_DATA",
            "rows_count": 0,
            "banner": "Sem dados consultados no Databricks — relatório não homologado.",
        }
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {
            "has_consulted_data": False,
            "status": "INVALID_DATA_FILE",
            "rows_count": 0,
            "banner": f"Arquivo dados.json inválido ({exc}) — relatório não homologado.",
        }

    rows = payload.get("rows", []) if isinstance(payload, dict) else (payload if isinstance(payload, list) else [])
    if not rows:
        return {
            "has_consulted_data": False,
            "status": "NO_CONSULTED_DATA",
            "rows_count": 0,
            "banner": "Sem dados consultados no Databricks — relatório não homologado.",
        }
    return {
        "has_consulted_data": True,
        "status": "DATA_PRESENT_UNHOMOLOGATED_UNTIL_COMPARED",
        "rows_count": len(rows),
        "banner": None,
    }


def render_matrix_html(
    matrix: dict[str, Any],
    data_readiness: dict[str, Any] | None = None,
) -> str:
    """Render an HTML table for the hierarchical matrix with explicit missing-data warning and no empty 0.00 total."""
    banner_html = ""
    has_consulted_data = True if data_readiness is None else bool(data_readiness.get("has_consulted_data", False))
    if data_readiness and not has_consulted_data:
        msg = str(data_readiness.get("banner") or "Sem dados consultados no Databricks — relatório não homologado.")
        banner_html = f'<div class="pbi-warning-banner" role="alert">{html.escape(msg)}</div>\n'

    value_cols = matrix.get("value_cols", [])
    headers = "".join(f"<th>{html.escape(str(c))}</th>" for c in value_cols)
    has_rows = has_consulted_data and int(matrix.get("source_row_count") or 0) > 0

    if not has_rows:
        colspan = max(1, 1 + len(value_cols))
        return (
            banner_html
            + '<table class="pbi-hierarchical-matrix">\n'
            + f"<thead><tr><th>Hierarquia</th>{headers}</tr></thead>\n"
            + "<tbody>\n"
            + f'<tr class="pbi-empty-row"><td colspan="{colspan}">Sem dados consultados — nenhum total calculado.</td></tr>\n'
            + "</tbody>\n"
            + "</table>"
        )

    body_rows: list[str] = []
    for row in matrix.get("visible_rows", []):
        indent = "&nbsp;" * (int(row["level"]) * 4)
        toggle = "▾ " if row["is_subtotal"] and row["expanded"] else ("▸ " if row["is_subtotal"] else "")
        cls = "pbi-subtotal-row" if row["is_subtotal"] else "pbi-leaf-row"
        cells = "".join(f"<td>{float(row['values'].get(c, 0.0)):.2f}</td>" for c in value_cols)
        body_rows.append(
            f'<tr class="{cls}" data-node-key="{html.escape(row["node_key"])}">'
            f"<td>{indent}{toggle}{html.escape(row['label'])}</td>{cells}</tr>"
        )

    grand = matrix.get("grand_total", {})
    total_cells = "".join(f"<td><strong>{float(grand.get(c, 0.0)):.2f}</strong></td>" for c in value_cols)
    return (
        banner_html
        + '<table class="pbi-hierarchical-matrix">\n'
        + f"<thead><tr><th>Hierarquia</th>{headers}</tr></thead>\n"
        + "<tbody>\n"
        + "\n".join(body_rows)
        + "\n</tbody>\n"
        + f'<tfoot><tr class="pbi-grand-total"><td><strong>Total Geral</strong></td>{total_cells}</tr></tfoot>\n'
        + "</table>"
    )
