"""Multi-table DAX Semantic Translator & Relationship Diagnostics (P1.1).

Addresses real-world multi-table Power BI migration failure modes without silent approximations:
  - Resolves local `VAR` scalar and virtual-table declarations BEFORE physical table lookups
    so virtual tables are never misreported as missing physical tables.
  - Inspects exact model relationships (`cardinality`, `cross_filtering`, `is_active`):
      * Single-direction relationships NEVER trigger false bidirectional diagnostics.
      * Many-to-many (`many_to_many`) relationships on the active join path return `pending`
        with `MANY_TO_MANY_BLOCKED` (bridge-table modeling required, zero silent approximation).
      * True `both_directions` relationships with `ALLCROSSFILTERED` or ambiguous cross-filter
        return `pending` with `BIDIRECTIONAL_AMBIGUOUS`.
  - Translates deterministic multi-table DAX constructs into Databricks SQL:
      * `SUM`, `COUNT`, `COUNTROWS`, `DISTINCTCOUNT`, `AVERAGE`, `MIN`, `MAX`, zero-safe `DIVIDE`
      * `CALCULATE` with `USERELATIONSHIP`, single-column `TREATAS`, `ALLCROSSFILTERED`,
        `TRIM(...) = ...`, `NOT ... IN {...}`, comparison predicates
      * `ISINSCOPE` + `SELECTEDVALUE` resolved against `VisualContext.group_by_columns`
      * Post-aggregation visual `measure_filters` and `TopNSpec` (`HAVING` / CTE + `QUALIFY`)
  - Explicitly blocks unsupported patterns (`TREATAS` multi-column, row iterators like `SUMX`,
    unaggregated funnel visuals) as `translation_status="pending"` with exact diagnostics.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

TABULAR_DAX_FUNCS = {
    "FILTER",
    "VALUES",
    "DISTINCT",
    "SUMMARIZE",
    "SUMMARIZECOLUMNS",
    "ADDCOLUMNS",
    "SELECTCOLUMNS",
    "ALL",
    "ALLEXCEPT",
    "ALLSELECTED",
    "TOPN",
    "UNION",
    "INTERSECT",
    "EXCEPT",
    "CALCULATETABLE",
    "TREATAS",
    "DATATABLE",
    "GENERATE",
}

ROW_ITERATOR_FUNCS = ("SUMX", "AVERAGEX", "COUNTX", "COUNTAX", "MINX", "MAXX", "RANKX", "PRODUCTX")

TABLE_COL_RE = re.compile(r"(?:'([^']+)'|([A-Za-z_][A-Za-z0-9_]*))\[([^\]]+)\]")
VAR_DECL_RE = re.compile(r"\bVAR\s+([A-Za-z_][A-Za-z0-9_]*)\s*=", re.IGNORECASE)


@dataclass
class TableSchema:
    name: str
    kind: str = "physical_table"  # physical_table | calculated_table | parameter_table | manual_table
    columns: list[str] = field(default_factory=list)
    measures: dict[str, str] = field(default_factory=dict)


@dataclass
class Relationship:
    from_table: str
    from_column: str
    to_table: str
    to_column: str
    is_active: bool = True
    cardinality: str = "many_to_one"  # many_to_one | one_to_many | one_to_one | many_to_many
    cross_filtering: str = "one_direction"  # one_direction | both_directions


@dataclass
class SemanticModel:
    tables: dict[str, TableSchema] = field(default_factory=dict)
    relationships: list[Relationship] = field(default_factory=list)

    def find_relationship(
        self,
        table_a: str,
        table_b: str,
        *,
        active_only: bool = True,
        col_pair: tuple[str, str, str, str] | None = None,
    ) -> list[Relationship]:
        matches: list[Relationship] = []
        for rel in self.relationships:
            if active_only and not rel.is_active:
                continue
            if col_pair is not None:
                t1, c1, t2, c2 = col_pair
                direct = (
                    rel.from_table == t1
                    and rel.from_column == c1
                    and rel.to_table == t2
                    and rel.to_column == c2
                )
                reverse = (
                    rel.from_table == t2
                    and rel.from_column == c2
                    and rel.to_table == t1
                    and rel.to_column == c1
                )
                if direct or reverse:
                    matches.append(rel)
            else:
                if {rel.from_table, rel.to_table} == {table_a, table_b}:
                    matches.append(rel)
        return matches


@dataclass
class MeasureFilter:
    measure_name: str
    operator: str  # ">", ">=", "<", "<=", "=", "<>"
    value: float


@dataclass
class TopNSpec:
    limit: int
    order_by_measure: str
    direction: str = "DESC"  # DESC | ASC
    include_ties: bool = False


@dataclass
class VisualContext:
    visual_id: str = "visual_default"
    visual_type: str = "card"
    group_by_columns: list[str] = field(default_factory=list)  # ["table.col", ...]
    measure_filters: list[MeasureFilter] = field(default_factory=list)
    top_n: TopNSpec | None = None
    unaggregated_columns: list[str] = field(default_factory=list)


@dataclass
class Diagnostic:
    code: str
    severity: str  # error | warning | info
    message: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class TranslationResult:
    measure_name: str
    dax_expression: str
    translation_status: str  # translated | partial | pending
    sql: str | None
    resolved_symbols: dict[str, str] = field(default_factory=dict)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    relationships_inspected: list[dict[str, Any]] = field(default_factory=list)
    visual_context_summary: dict[str, Any] = field(default_factory=dict)


def _split_top_level(expr: str, sep: str = ",") -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth_paren = 0
    depth_brace = 0
    depth_bracket = 0
    in_double = False
    in_single = False
    i = 0
    while i < len(expr):
        ch = expr[i]
        if ch == '"' and not in_single:
            in_double = not in_double
            buf.append(ch)
        elif ch == "'" and not in_double:
            in_single = not in_single
            buf.append(ch)
        elif not in_double and not in_single:
            if ch == "(":
                depth_paren += 1
            elif ch == ")":
                depth_paren = max(0, depth_paren - 1)
            elif ch == "{":
                depth_brace += 1
            elif ch == "}":
                depth_brace = max(0, depth_brace - 1)
            elif ch == "[":
                depth_bracket += 1
            elif ch == "]":
                depth_bracket = max(0, depth_bracket - 1)
            if ch == sep and depth_paren == 0 and depth_brace == 0 and depth_bracket == 0:
                parts.append("".join(buf).strip())
                buf = []
                i += 1
                continue
            buf.append(ch)
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _strip_outer_parens(expr: str) -> str:
    s = expr.strip()
    while s.startswith("(") and s.endswith(")"):
        depth = 0
        matched = True
        in_str = False
        for idx, ch in enumerate(s):
            if ch == '"':
                in_str = not in_str
            elif not in_str:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0 and idx < len(s) - 1:
                        matched = False
                        break
        if matched:
            s = s[1:-1].strip()
        else:
            break
    return s


def _match_func_call(expr: str, func_name: str) -> list[str] | None:
    s = _strip_outer_parens(expr)
    m = re.match(rf"^{func_name}\s*\((.*)\)$", s, re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    # Confirm that the opening '(' matches the final ')'
    open_idx = s.find("(")
    depth = 0
    in_str = False
    for idx in range(open_idx, len(s)):
        ch = s[idx]
        if ch == '"':
            in_str = not in_str
        elif not in_str:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0 and idx < len(s) - 1:
                    return None
    return _split_top_level(m.group(1), ",")


def extract_var_bindings(dax_expr: str) -> tuple[dict[str, tuple[str, str]], str]:
    """Parse DAX `VAR <name> = <expr> ... RETURN <body>`.

    Returns `(bindings, body)` where `bindings[name] = (kind, raw_expr)` and `kind` is
    `"virtual_table_var"` or `"local_var"`.
    """
    text = dax_expr.strip()
    return_match = None
    # Locate top-level RETURN keyword outside quotes/parens
    depth = 0
    in_double = False
    in_single = False
    for m in re.finditer(r"\bRETURN\b", text, re.IGNORECASE):
        pos = m.start()
        prefix = text[:pos]
        depth = 0
        in_double = False
        in_single = False
        for ch in prefix:
            if ch == '"' and not in_single:
                in_double = not in_double
            elif ch == "'" and not in_double:
                in_single = not in_single
            elif not in_double and not in_single:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
        if depth == 0 and not in_double and not in_single:
            return_match = m
            break

    if not return_match:
        return {}, text

    header = text[: return_match.start()]
    body = text[return_match.end() :].strip()
    matches = list(VAR_DECL_RE.finditer(header))
    bindings: dict[str, tuple[str, str]] = {}
    for idx, m in enumerate(matches):
        name = m.group(1)
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(header)
        rhs = header[start:end].strip()
        head_func_m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*\(", rhs)
        kind = (
            "virtual_table_var"
            if head_func_m and head_func_m.group(1).upper() in TABULAR_DAX_FUNCS
            else "local_var"
        )
        bindings[name] = (kind, rhs)
    return bindings, body


def _parse_table_col(token: str) -> tuple[str, str] | None:
    m = TABLE_COL_RE.fullmatch(token.strip())
    if not m:
        return None
    table = m.group(1) or m.group(2)
    col = m.group(3)
    return table, col


def _extract_table_col_refs(expr: str) -> list[tuple[str, str]]:
    refs: list[tuple[str, str]] = []
    for m in TABLE_COL_RE.finditer(expr):
        table = m.group(1) or m.group(2)
        col = m.group(3)
        refs.append((table, col))
    return refs


def _normalize_group_col(col_spec: str) -> tuple[str, str] | None:
    if "[" in col_spec and col_spec.endswith("]"):
        return _parse_table_col(col_spec)
    if "." in col_spec:
        t, c = col_spec.split(".", 1)
        return t.strip().strip("'"), c.strip().strip("[]")
    return None


def _sql_literal(raw: str) -> str:
    s = raw.strip()
    if s.startswith('"') and s.endswith('"'):
        inner = s[1:-1].replace("'", "''")
        return f"'{inner}'"
    if s.startswith("'") and s.endswith("'"):
        return s
    return s


def _translate_filter_predicate(
    pred: str,
    local_scalars: dict[str, str],
    referenced_tables: set[str],
    diagnostics: list[Diagnostic],
    activated_rels: list[tuple[str, str, str, str]],
    allcrossfiltered_tables: list[str],
) -> str | None:
    s = _strip_outer_parens(pred)

    # Substitute known scalar VARs (word boundary)
    for var_name, var_val in local_scalars.items():
        s = re.sub(rf"\b{re.escape(var_name)}\b", var_val, s)

    # USERELATIONSHIP(A[c1], B[c2])
    userel_args = _match_func_call(s, "USERELATIONSHIP")
    if userel_args is not None:
        if len(userel_args) != 2:
            diagnostics.append(
                Diagnostic(
                    code="INVALID_USERELATIONSHIP",
                    severity="error",
                    message="USERELATIONSHIP requires exactly 2 column arguments.",
                )
            )
            return None
        left = _parse_table_col(userel_args[0])
        right = _parse_table_col(userel_args[1])
        if not left or not right:
            diagnostics.append(
                Diagnostic(
                    code="INVALID_USERELATIONSHIP",
                    severity="error",
                    message=f"Could not parse USERELATIONSHIP endpoints: {pred}",
                )
            )
            return None
        activated_rels.append((left[0], left[1], right[0], right[1]))
        referenced_tables.add(left[0])
        referenced_tables.add(right[0])
        return ""  # Modifier handled in JOIN resolution

    # ALLCROSSFILTERED(Table)
    acf_args = _match_func_call(s, "ALLCROSSFILTERED")
    if acf_args is not None:
        if len(acf_args) == 1:
            tname = acf_args[0].strip().strip("'")
            allcrossfiltered_tables.append(tname)
            return ""
        diagnostics.append(
            Diagnostic(
                code="INVALID_ALLCROSSFILTERED",
                severity="error",
                message=f"ALLCROSSFILTERED expects 1 table argument: {pred}",
            )
        )
        return None

    # TREATAS(source_table_expr, target_col1, [target_col2, ...])
    treatas_args = _match_func_call(s, "TREATAS")
    if treatas_args is not None:
        if len(treatas_args) != 2:
            diagnostics.append(
                Diagnostic(
                    code="TREATAS_MULTICOLUMN_UNSUPPORTED",
                    severity="error",
                    message="Multi-column TREATAS is not supported for automatic SQL translation and remains pending.",
                    details={"expression": pred, "target_columns": len(treatas_args) - 1},
                )
            )
            return None
        src_expr = treatas_args[0].strip()
        dst_col = _parse_table_col(treatas_args[1])
        src_args = _match_func_call(src_expr, "VALUES") or _match_func_call(src_expr, "DISTINCT")
        if not src_args or len(src_args) != 1 or not dst_col:
            diagnostics.append(
                Diagnostic(
                    code="TREATAS_SOURCE_UNSUPPORTED",
                    severity="error",
                    message="TREATAS requires single-column VALUES(...) or DISTINCT(...) source.",
                    details={"expression": pred},
                )
            )
            return None
        src_col = _parse_table_col(src_args[0])
        if not src_col:
            diagnostics.append(
                Diagnostic(
                    code="TREATAS_SOURCE_UNSUPPORTED",
                    severity="error",
                    message=f"Invalid TREATAS source column: {src_args[0]}",
                )
            )
            return None
        referenced_tables.add(dst_col[0])
        return f"{dst_col[0]}.{dst_col[1]} IN (SELECT DISTINCT {src_col[0]}.{src_col[1]} FROM {src_col[0]})"

    # NOT Table[Col] IN { ... } or Table[Col] IN { ... }
    m_in = re.fullmatch(
        r"(NOT\s+)?(?:'([^']+)'|([A-Za-z_][A-Za-z0-9_]*))\[([^\]]+)\]\s+IN\s*\{(.*)\}",
        s,
        re.IGNORECASE | re.DOTALL,
    )
    if m_in:
        is_not = bool(m_in.group(1))
        tname = m_in.group(2) or m_in.group(3)
        cname = m_in.group(4)
        vals = [_sql_literal(v) for v in _split_top_level(m_in.group(5), ",")]
        referenced_tables.add(tname)
        op = "NOT IN" if is_not else "IN"
        return f"{tname}.{cname} {op} ({', '.join(vals)})"

    # TRIM(Table[Col]) = "value"
    m_trim = re.fullmatch(
        r"TRIM\s*\(\s*(?:'([^']+)'|([A-Za-z_][A-Za-z0-9_]*))\[([^\]]+)\]\s*\)\s*(=|<>|!=)\s*(.+)",
        s,
        re.IGNORECASE,
    )
    if m_trim:
        tname = m_trim.group(1) or m_trim.group(2)
        cname = m_trim.group(3)
        op = "<>" if m_trim.group(4) in ("<>", "!=") else "="
        rhs = _sql_literal(m_trim.group(5))
        referenced_tables.add(tname)
        return f"TRIM({tname}.{cname}) {op} {rhs}"

    # Simple comparison: Table[Col] <op> <literal>
    m_cmp = re.fullmatch(
        r"(?:'([^']+)'|([A-Za-z_][A-Za-z0-9_]*))\[([^\]]+)\]\s*(>=|<=|<>|!=|=|>|<)\s*(.+)",
        s,
    )
    if m_cmp:
        tname = m_cmp.group(1) or m_cmp.group(2)
        cname = m_cmp.group(3)
        op = "<>" if m_cmp.group(4) == "!=" else m_cmp.group(4)
        rhs = _sql_literal(m_cmp.group(5))
        referenced_tables.add(tname)
        return f"{tname}.{cname} {op} {rhs}"

    diagnostics.append(
        Diagnostic(
            code="UNSUPPORTED_FILTER_PREDICATE",
            severity="error",
            message=f"Unsupported CALCULATE filter predicate kept as pending: {pred}",
        )
    )
    return None


def _translate_scalar_expr(
    expr: str,
    model: SemanticModel,
    scope_cols: set[tuple[str, str]],
    referenced_tables: set[str],
    diagnostics: list[Diagnostic],
    local_scalars: dict[str, str],
) -> str | None:
    s = _strip_outer_parens(expr)

    # Check unsupported row iterators immediately
    for iter_fn in ROW_ITERATOR_FUNCS:
        if re.search(rf"\b{iter_fn}\s*\(", s, re.IGNORECASE):
            diagnostics.append(
                Diagnostic(
                    code="UNSUPPORTED_ROW_ITERATOR",
                    severity="error",
                    message=f"Row iterator {iter_fn} requires context transition and is kept pending (no silent approximation).",
                    details={"iterator": iter_fn, "expression": expr},
                )
            )
            return None

    # IF(ISINSCOPE(T[C]), then_expr, else_expr)
    if_args = _match_func_call(s, "IF")
    if if_args is not None and len(if_args) in (2, 3):
        cond_scope = _match_func_call(if_args[0], "ISINSCOPE")
        if cond_scope is not None and len(cond_scope) == 1:
            tc = _parse_table_col(cond_scope[0])
            if tc is None:
                diagnostics.append(
                    Diagnostic(
                        code="INVALID_ISINSCOPE",
                        severity="error",
                        message=f"Could not parse ISINSCOPE column: {if_args[0]}",
                    )
                )
                return None
            chosen = if_args[1] if tc in scope_cols else (if_args[2] if len(if_args) == 3 else "NULL")
            return _translate_scalar_expr(chosen, model, scope_cols, referenced_tables, diagnostics, local_scalars)

    # SELECTEDVALUE(T[C], [default])
    sv_args = _match_func_call(s, "SELECTEDVALUE")
    if sv_args is not None and len(sv_args) in (1, 2):
        tc = _parse_table_col(sv_args[0])
        if not tc:
            diagnostics.append(
                Diagnostic(
                    code="INVALID_SELECTEDVALUE",
                    severity="error",
                    message=f"Invalid SELECTEDVALUE column: {sv_args[0]}",
                )
            )
            return None
        referenced_tables.add(tc[0])
        default_sql = _sql_literal(sv_args[1]) if len(sv_args) == 2 else "NULL"
        return f"COALESCE(CASE WHEN COUNT(DISTINCT {tc[0]}.{tc[1]}) = 1 THEN MAX({tc[0]}.{tc[1]}) END, {default_sql})"

    # DIVIDE(num, den, [alt])
    div_args = _match_func_call(s, "DIVIDE")
    if div_args is not None and len(div_args) in (2, 3):
        num_sql = _translate_scalar_expr(div_args[0], model, scope_cols, referenced_tables, diagnostics, local_scalars)
        den_sql = _translate_scalar_expr(div_args[1], model, scope_cols, referenced_tables, diagnostics, local_scalars)
        if num_sql is None or den_sql is None:
            return None
        alt_sql = _sql_literal(div_args[2]) if len(div_args) == 3 else "NULL"
        return f"COALESCE(({num_sql}) / NULLIF({den_sql}, 0), {alt_sql})"

    # COUNTROWS(Table)
    cr_args = _match_func_call(s, "COUNTROWS")
    if cr_args is not None and len(cr_args) == 1:
        tname = cr_args[0].strip().strip("'")
        referenced_tables.add(tname)
        return "COUNT(*)"

    # Standard aggregations
    agg_map = {
        "SUM": "SUM",
        "COUNT": "COUNT",
        "AVERAGE": "AVG",
        "MIN": "MIN",
        "MAX": "MAX",
        "DISTINCTCOUNT": "COUNT(DISTINCT {col})",
    }
    for dax_fn, sql_fn in agg_map.items():
        args = _match_func_call(s, dax_fn)
        if args is not None and len(args) == 1:
            tc = _parse_table_col(args[0])
            if not tc:
                diagnostics.append(
                    Diagnostic(
                        code="INVALID_AGGREGATION_ARG",
                        severity="error",
                        message=f"Could not resolve column inside {dax_fn}: {args[0]}",
                    )
                )
                return None
            referenced_tables.add(tc[0])
            col_sql = f"{tc[0]}.{tc[1]}"
            if "{col}" in sql_fn:
                return sql_fn.format(col=col_sql)
            return f"{sql_fn}({col_sql})"

    if s.upper() == "NULL" or s.startswith('"') or re.fullmatch(r"-?\d+(?:\.\d+)?", s):
        return _sql_literal(s)

    diagnostics.append(
        Diagnostic(
            code="UNSUPPORTED_DAX_EXPRESSION",
            severity="error",
            message=f"DAX expression not supported for deterministic SQL translation: {s}",
        )
    )
    return None


def translate_dax_measure(
    measure_name: str,
    dax_expression: str,
    model: SemanticModel,
    visual_context: VisualContext | None = None,
) -> TranslationResult:
    """Translate a DAX measure into Databricks SQL with full symbol/relationship diagnostics."""
    ctx = visual_context or VisualContext()
    diagnostics: list[Diagnostic] = []
    resolved_symbols: dict[str, str] = {}
    inspected_rels: list[dict[str, Any]] = []

    ctx_summary = {
        "visual_id": ctx.visual_id,
        "visual_type": ctx.visual_type,
        "group_by_columns": list(ctx.group_by_columns),
        "measure_filters": [
            {"measure_name": mf.measure_name, "operator": mf.operator, "value": mf.value}
            for mf in ctx.measure_filters
        ],
        "top_n": (
            {
                "limit": ctx.top_n.limit,
                "order_by_measure": ctx.top_n.order_by_measure,
                "direction": ctx.top_n.direction,
                "include_ties": ctx.top_n.include_ties,
            }
            if ctx.top_n
            else None
        ),
        "unaggregated_columns": list(ctx.unaggregated_columns),
    }

    # Block unaggregated funnels immediately (no ad-hoc aggregation allowed)
    if ctx.visual_type.lower() == "funnel" and ctx.unaggregated_columns:
        diagnostics.append(
            Diagnostic(
                code="UNAGGREGATED_FUNNEL_BLOCKED",
                severity="error",
                message="Funnel visual references unaggregated columns; ad-hoc aggregation is forbidden.",
                details={"unaggregated_columns": list(ctx.unaggregated_columns)},
            )
        )
        return TranslationResult(
            measure_name=measure_name,
            dax_expression=dax_expression,
            translation_status="pending",
            sql=None,
            resolved_symbols=resolved_symbols,
            diagnostics=diagnostics,
            relationships_inspected=inspected_rels,
            visual_context_summary=ctx_summary,
        )

    # 1. Resolve VAR declarations BEFORE physical table lookups
    var_bindings, body_expr = extract_var_bindings(dax_expression)
    local_scalars: dict[str, str] = {}
    for vname, (vkind, vrhs) in var_bindings.items():
        resolved_symbols[vname] = vkind
        if vkind == "local_var":
            local_scalars[vname] = vrhs

    # Record known model tables referenced in expression or visual context
    scope_cols: set[tuple[str, str]] = set()
    group_by_sql: list[str] = []
    group_by_tables: set[str] = set()
    for gcol in ctx.group_by_columns:
        parsed = _normalize_group_col(gcol)
        if parsed:
            scope_cols.add(parsed)
            group_by_sql.append(f"{parsed[0]}.{parsed[1]}")
            group_by_tables.add(parsed[0])

    for tname, cname in _extract_table_col_refs(dax_expression) + list(scope_cols):
        if tname in resolved_symbols:
            continue
        if tname in model.tables:
            resolved_symbols[tname] = model.tables[tname].kind
            if cname not in model.tables[tname].columns and cname not in model.tables[tname].measures:
                diagnostics.append(
                    Diagnostic(
                        code="MISSING_COLUMN",
                        severity="error",
                        message=f"Column {tname}[{cname}] not found in semantic model.",
                        details={"table": tname, "column": cname},
                    )
                )
        else:
            resolved_symbols[tname] = "missing_table"
            diagnostics.append(
                Diagnostic(
                    code="MISSING_TABLE",
                    severity="error",
                    message=f"Table '{tname}' not found in semantic model.",
                    details={"table": tname},
                )
            )

    if any(d.severity == "error" for d in diagnostics):
        return TranslationResult(
            measure_name=measure_name,
            dax_expression=dax_expression,
            translation_status="pending",
            sql=None,
            resolved_symbols=resolved_symbols,
            diagnostics=diagnostics,
            relationships_inspected=inspected_rels,
            visual_context_summary=ctx_summary,
        )

    # 2. Unpack outer CALCULATE if present
    referenced_tables: set[str] = set()
    where_clauses: list[str] = []
    activated_rels: list[tuple[str, str, str, str]] = []
    allcrossfiltered_tables: list[str] = []

    calc_args = _match_func_call(body_expr, "CALCULATE")
    if calc_args is not None:
        inner_expr = calc_args[0]
        for f_arg in calc_args[1:]:
            pred_sql = _translate_filter_predicate(
                f_arg,
                local_scalars,
                referenced_tables,
                diagnostics,
                activated_rels,
                allcrossfiltered_tables,
            )
            if pred_sql is None:
                return TranslationResult(
                    measure_name=measure_name,
                    dax_expression=dax_expression,
                    translation_status="pending",
                    sql=None,
                    resolved_symbols=resolved_symbols,
                    diagnostics=diagnostics,
                    relationships_inspected=inspected_rels,
                    visual_context_summary=ctx_summary,
                )
            if pred_sql:
                where_clauses.append(pred_sql)
    else:
        inner_expr = body_expr

    # 3. Translate core expression
    agg_tables: set[str] = set()
    agg_sql = _translate_scalar_expr(inner_expr, model, scope_cols, agg_tables, diagnostics, local_scalars)
    if agg_sql is None or any(d.severity == "error" for d in diagnostics):
        return TranslationResult(
            measure_name=measure_name,
            dax_expression=dax_expression,
            translation_status="pending",
            sql=None,
            resolved_symbols=resolved_symbols,
            diagnostics=diagnostics,
            relationships_inspected=inspected_rels,
            visual_context_summary=ctx_summary,
        )

    referenced_tables.update(agg_tables)
    referenced_tables.update(group_by_tables)

    # Choose base table (prefer fact table from core aggregation)
    base_table = min(agg_tables) if agg_tables else (min(referenced_tables) if referenced_tables else "")
    if not base_table:
        diagnostics.append(
            Diagnostic(
                code="NO_BASE_TABLE",
                severity="error",
                message="Could not determine base table for measure.",
            )
        )
        return TranslationResult(
            measure_name=measure_name,
            dax_expression=dax_expression,
            translation_status="pending",
            sql=None,
            resolved_symbols=resolved_symbols,
            diagnostics=diagnostics,
            relationships_inspected=inspected_rels,
            visual_context_summary=ctx_summary,
        )

    # Validate USERELATIONSHIP inactive edges
    explicit_join_by_table: dict[str, Relationship] = {}
    for t1, c1, t2, c2 in activated_rels:
        found = model.find_relationship(t1, t2, active_only=False, col_pair=(t1, c1, t2, c2))
        if not found:
            diagnostics.append(
                Diagnostic(
                    code="INACTIVE_RELATIONSHIP_NOT_FOUND",
                    severity="error",
                    message=f"USERELATIONSHIP({t1}[{c1}], {t2}[{c2}]) does not match any relationship in the model.",
                    details={"from": f"{t1}.{c1}", "to": f"{t2}.{c2}"},
                )
            )
            return TranslationResult(
                measure_name=measure_name,
                dax_expression=dax_expression,
                translation_status="pending",
                sql=None,
                resolved_symbols=resolved_symbols,
                diagnostics=diagnostics,
                relationships_inspected=inspected_rels,
                visual_context_summary=ctx_summary,
            )
        rel = found[0]
        other = rel.to_table if rel.from_table == base_table else rel.from_table
        explicit_join_by_table[other] = rel

    # 4. Resolve joins and inspect relationship cardinality / cross-filtering
    join_clauses: list[str] = []
    other_tables = sorted(t for t in referenced_tables if t != base_table)
    for target in other_tables:
        if target in explicit_join_by_table:
            rels = [explicit_join_by_table[target]]
        else:
            rels = model.find_relationship(base_table, target, active_only=True)

        if not rels:
            diagnostics.append(
                Diagnostic(
                    code="MISSING_ACTIVE_RELATIONSHIP",
                    severity="error",
                    message=f"No active relationship between '{base_table}' and '{target}'; refusing to infer join.",
                    details={"base_table": base_table, "target_table": target},
                )
            )
            return TranslationResult(
                measure_name=measure_name,
                dax_expression=dax_expression,
                translation_status="pending",
                sql=None,
                resolved_symbols=resolved_symbols,
                diagnostics=diagnostics,
                relationships_inspected=inspected_rels,
                visual_context_summary=ctx_summary,
            )

        rel = rels[0]
        inspected_rels.append(
            {
                "from": f"{rel.from_table}.{rel.from_column}",
                "to": f"{rel.to_table}.{rel.to_column}",
                "is_active": rel.is_active,
                "cardinality": rel.cardinality,
                "cross_filtering": rel.cross_filtering,
            }
        )

        if rel.cardinality == "many_to_many":
            diagnostics.append(
                Diagnostic(
                    code="MANY_TO_MANY_BLOCKED",
                    severity="error",
                    message=(
                        f"Many-to-many relationship between '{rel.from_table}' and '{rel.to_table}' "
                        "requires explicit bridge-table modeling; blocked without silent approximation."
                    ),
                    details={"from_table": rel.from_table, "to_table": rel.to_table},
                )
            )
            return TranslationResult(
                measure_name=measure_name,
                dax_expression=dax_expression,
                translation_status="pending",
                sql=None,
                resolved_symbols=resolved_symbols,
                diagnostics=diagnostics,
                relationships_inspected=inspected_rels,
                visual_context_summary=ctx_summary,
            )

        if rel.cross_filtering == "both_directions" and (
            target in allcrossfiltered_tables or base_table in allcrossfiltered_tables or len(rels) > 1
        ):
            diagnostics.append(
                Diagnostic(
                    code="BIDIRECTIONAL_AMBIGUOUS",
                    severity="error",
                    message=(
                        f"Bidirectional cross-filtering on '{rel.from_table}' <-> '{rel.to_table}' "
                        "is ambiguous for automatic SQL translation; kept pending."
                    ),
                    details={"from_table": rel.from_table, "to_table": rel.to_table},
                )
            )
            return TranslationResult(
                measure_name=measure_name,
                dax_expression=dax_expression,
                translation_status="pending",
                sql=None,
                resolved_symbols=resolved_symbols,
                diagnostics=diagnostics,
                relationships_inspected=inspected_rels,
                visual_context_summary=ctx_summary,
            )

        join_clauses.append(f"LEFT JOIN {target} ON {rel.from_table}.{rel.from_column} = {rel.to_table}.{rel.to_column}")

    # 5. Assemble deterministic SQL (with post-aggregation filters & Top N in outer query)
    select_cols = [*group_by_sql, f"{agg_sql} AS metric_value"]
    lines = [f"SELECT {', '.join(select_cols)}", f"FROM {base_table}"]
    lines.extend(join_clauses)
    if where_clauses:
        lines.append("WHERE " + " AND ".join(where_clauses))
    if group_by_sql:
        lines.append("GROUP BY " + ", ".join(group_by_sql))
    base_sql = "\n".join(lines)

    if ctx.measure_filters or ctx.top_n:
        outer_lines = ["WITH base_agg AS (", *[f"  {ln}" for ln in base_sql.splitlines()], ")", "SELECT *", "FROM base_agg"]
        if ctx.measure_filters:
            mf_conds = [f"metric_value {mf.operator} {mf.value}" for mf in ctx.measure_filters]
            outer_lines.append("WHERE " + " AND ".join(mf_conds))
        if ctx.top_n:
            rank_fn = "DENSE_RANK()" if ctx.top_n.include_ties else "ROW_NUMBER()"
            direction = "ASC" if ctx.top_n.direction.upper() == "ASC" else "DESC"
            outer_lines.append(f"QUALIFY {rank_fn} OVER (ORDER BY metric_value {direction}) <= {int(ctx.top_n.limit)}")
        final_sql = "\n".join(outer_lines)
    else:
        final_sql = base_sql

    return TranslationResult(
        measure_name=measure_name,
        dax_expression=dax_expression,
        translation_status="translated",
        sql=final_sql,
        resolved_symbols=resolved_symbols,
        diagnostics=diagnostics,
        relationships_inspected=inspected_rels,
        visual_context_summary=ctx_summary,
    )
