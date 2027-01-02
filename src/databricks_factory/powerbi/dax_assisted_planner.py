"""Assisted SQL Planner for Blocked Complex DAX Patterns (v6.1.0).

Generates human-reviewable SQL templates for measures that `dax_translator.py`
honestly blocked as `pending` (`M:N`, `SUMX`, `RANKX`/Top N, bidirectional).

CRITICAL INVARIANT: This module NEVER promotes a `pending` measure to
`translated`. Every returned plan carries `original_status = "pending"` and
`requires_human_approval = True`.
"""

from __future__ import annotations

import re
from typing import Any

_SUMX_BINOP_RE = re.compile(
    r"SUMX\s*\(\s*'?([A-Za-z0-9_ ]+)'?\s*,\s*"
    r"'?([A-Za-z0-9_ ]+)'?\s*\[\s*([^\]]+)\s*\]\s*([*+\-/])\s*"
    r"'?([A-Za-z0-9_ ]+)'?\s*\[\s*([^\]]+)\s*\]\s*\)",
    re.IGNORECASE,
)
_RANKX_RE = re.compile(
    r"RANKX\s*\(\s*(?:ALL|ALLSELECTED)?\s*\(\s*'?([A-Za-z0-9_ ]+)'?\s*(?:\[\s*([^\]]+)\s*\])?\s*\)\s*,\s*([^,)]+)",
    re.IGNORECASE,
)


def _quote_ident(name: str) -> str:
    clean = str(name or "").strip().strip("`")
    return f"`{clean}`"


def build_assisted_dax_plan(
    *,
    measure_name: str,
    dax_expression: str,
    diagnostic_codes: list[str] | None = None,
    relationships: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a human-reviewable SQL plan for a blocked (`pending`) DAX measure."""
    expr = str(dax_expression or "").strip()
    codes = [str(c).upper() for c in (diagnostic_codes or [])]
    rels = relationships or []

    # 1. Many-to-many bridge table plan
    mn_rels = [r for r in rels if str(r.get("cardinality", "")).lower() == "many_to_many"]
    if "MANY_TO_MANY_BLOCKED" in codes or mn_rels:
        rel = mn_rels[0] if mn_rels else (rels[0] if rels else {})
        left_tbl = str(rel.get("from_table") or "Fato")
        left_col = str(rel.get("from_column") or "chave_id")
        right_tbl = str(rel.get("to_table") or "Dimensao")
        right_col = str(rel.get("to_column") or left_col)
        bridge_name = f"bridge_{left_tbl.lower().replace(' ', '_')}_{right_tbl.lower().replace(' ', '_')}"
        proposed_sql = (
            f"-- Passo 1 (Revisão Humana Obrigatória): materializar tabela-ponte de grão único\n"
            f"CREATE OR REPLACE VIEW {_quote_ident(bridge_name)} AS\n"
            f"SELECT DISTINCT {_quote_ident(left_col)} AS join_key\n"
            f"FROM {_quote_ident(left_tbl)}\n"
            f"WHERE {_quote_ident(left_col)} IS NOT NULL;\n\n"
            f"-- Passo 2: agregar lado fato no grão da chave antes de cruzar com {_quote_ident(right_tbl)}\n"
            f"WITH fact_agg AS (\n"
            f"  SELECT {_quote_ident(left_col)} AS join_key, COUNT(*) AS row_cnt\n"
            f"  FROM {_quote_ident(left_tbl)}\n"
            f"  GROUP BY {_quote_ident(left_col)}\n"
            f")\n"
            f"SELECT d.{_quote_ident(right_col)}, SUM(f.row_cnt) AS aggregated_metric\n"
            f"FROM {_quote_ident(right_tbl)} d\n"
            f"INNER JOIN {_quote_ident(bridge_name)} b ON d.{_quote_ident(right_col)} = b.join_key\n"
            f"INNER JOIN fact_agg f ON b.join_key = f.join_key\n"
            f"GROUP BY d.{_quote_ident(right_col)}"
        )
        return {
            "measure_name": measure_name,
            "original_status": "pending",
            "requires_human_approval": True,
            "pattern": "many_to_many_bridge",
            "diagnostic_codes": codes,
            "dax_expression": expr,
            "proposed_sql": proposed_sql,
            "review_checklist": [
                f"Confirmar chave de junção única entre {left_tbl}.{left_col} e {right_tbl}.{right_col}.",
                "Validar se não há duplicação de soma ao cruzar com atributos da dimensão.",
                "Homologar totais contra o Power BI Desktop antes de promover para Metric View.",
            ],
        }

    # 2. SUMX row-level arithmetic on single physical table -> 2-stage CTE (executable in Spark SQL!)
    sumx_m = _SUMX_BINOP_RE.search(expr)
    if sumx_m:
        iter_tbl = sumx_m.group(1).strip()
        t_left, col_left, op, t_right, col_right = (
            sumx_m.group(2).strip(),
            sumx_m.group(3).strip(),
            sumx_m.group(4).strip(),
            sumx_m.group(5).strip(),
            sumx_m.group(6).strip(),
        )
        if t_left.lower() == iter_tbl.lower() and t_right.lower() == iter_tbl.lower():
            if op == "/":
                row_expr = (
                    f"CASE WHEN {_quote_ident(col_right)} = 0 THEN NULL "
                    f"ELSE {_quote_ident(col_left)} / {_quote_ident(col_right)} END"
                )
            else:
                row_expr = f"({_quote_ident(col_left)} {op} {_quote_ident(col_right)})"
            proposed_sql = (
                f"WITH row_eval AS (\n"
                f"  SELECT {row_expr} AS row_value\n"
                f"  FROM {_quote_ident(iter_tbl)}\n"
                f")\n"
                f"SELECT SUM(row_value) AS {_quote_ident(measure_name)}\n"
                f"FROM row_eval"
            )
            return {
                "measure_name": measure_name,
                "original_status": "pending",
                "requires_human_approval": True,
                "pattern": "sumx_row_eval_cte",
                "diagnostic_codes": codes,
                "dax_expression": expr,
                "proposed_sql": proposed_sql,
                "review_checklist": [
                    f"Confirmar que {iter_tbl} não depende de filtros externos de transição de contexto.",
                    "Validar tratamento de valores NULL na expressão linha a linha.",
                    "Comparar resultado do CTE em PySpark/Databricks com o Power BI Desktop.",
                ],
            }

    # 3. RANKX / Top N post-aggregation window CTE
    rankx_m = _RANKX_RE.search(expr)
    if rankx_m or "RANKX" in expr.upper() or "POST_AGG" in " ".join(codes):
        tbl = rankx_m.group(1).strip() if rankx_m else "Fato"
        dim_col = (rankx_m.group(2) or "dimensao").strip() if rankx_m else "dimensao"
        proposed_sql = (
            f"WITH base_agg AS (\n"
            f"  SELECT {_quote_ident(dim_col)} AS dim_key, SUM(metric_col) AS metric_val\n"
            f"  FROM {_quote_ident(tbl)}\n"
            f"  GROUP BY {_quote_ident(dim_col)}\n"
            f"),\n"
            f"ranked AS (\n"
            f"  SELECT dim_key, metric_val,\n"
            f"         DENSE_RANK() OVER (ORDER BY metric_val DESC) AS rnk\n"
            f"  FROM base_agg\n"
            f")\n"
            f"SELECT dim_key, metric_val, rnk\n"
            f"FROM ranked\n"
            f"ORDER BY rnk ASC"
        )
        return {
            "measure_name": measure_name,
            "original_status": "pending",
            "requires_human_approval": True,
            "pattern": "rankx_topn_window_cte",
            "diagnostic_codes": codes,
            "dax_expression": expr,
            "proposed_sql": proposed_sql,
            "review_checklist": [
                "Confirmar regra de empates do DAX (SKIP -> RANK() vs DENSE -> DENSE_RANK()).",
                "Aplicar filtro Top N (WHERE rnk <= N) somente após a agregação no CTE ranked.",
                "Validar empates na fronteira do Top N contra o Power BI Desktop.",
            ],
        }

    # 4. Generic fallback plan for any other blocked pending measure
    return {
        "measure_name": measure_name,
        "original_status": "pending",
        "requires_human_approval": True,
        "pattern": "manual_review_required",
        "diagnostic_codes": codes,
        "dax_expression": expr,
        "proposed_sql": (
            f"-- Revisão técnica obrigatória para a medida {_quote_ident(measure_name)}\n"
            f"-- Códigos de bloqueio: {', '.join(codes) or 'PENDING_MANUAL'}\n"
            f"-- Expressão DAX original preservada sem aproximação silenciosa."
        ),
        "review_checklist": [
            "Analisar o contexto de filtro do visual e o grão de agregação no Power BI Desktop.",
            "Criar teste unitário sintético (TDD RED -> GREEN) antes de materializar na UC Metric View.",
        ],
    }


def build_assisted_plans_for_translations(
    dax_translations: dict[str, dict[str, Any]],
    *,
    relationships: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Generate assisted SQL plans for every measure currently in `pending` state."""
    plans: list[dict[str, Any]] = []
    for mname, info in sorted(dax_translations.items()):
        stat = str(info.get("translation_status") or info.get("status") or "").lower()
        if stat != "pending":
            continue
        diag_codes = [str(d.get("code") or "") for d in (info.get("diagnostics") or []) if isinstance(d, dict)]
        plans.append(
            build_assisted_dax_plan(
                measure_name=mname,
                dax_expression=str(info.get("dax") or ""),
                diagnostic_codes=diag_codes,
                relationships=relationships,
            )
        )
    return {
        "ok": True,
        "policy": "zero_silent_approximation_human_approval_required",
        "pending_measures_count": len(plans),
        "plans": plans,
    }
