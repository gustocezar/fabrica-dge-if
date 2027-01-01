"""Power Query M Dynamic Calendar & Transformation Engine (P1.2).

Compiles and evaluates Power Query M calendar pipelines without substituting hardcoded dates:
  - Supports `List.Dates(#date(Y, M, D), count, #duration(1, 0, 0, 0))` and `Duration.Days(End - Start) + 1`
  - Supports `Table.SelectRows(..., each [Col] <op> Date.From(DateTime.LocalNow()))`
    -> evaluates dynamically against injectable `reference_now` (default: current UTC date)
    -> compiles to Databricks SQL using `CURRENT_DATE()` (NEVER a static literal cutoff)
  - Supports typed `Table.AddColumn` derivations:
      * `Date.Year([Col])` -> `YEAR(...)` (`int`)
      * `Date.Month([Col])` -> `MONTH(...)` (`int`)
      * `Date.Day([Col])` -> `DAY(...)` (`int`)
      * `Date.QuarterOfYear([Col])` -> `QUARTER(...)` (`int`)
      * `Date.StartOfMonth([Col])` -> `DATE_TRUNC('MONTH', ...)` (`date`)
      * `Date.ToText([Col], "yyyy-MM")` -> `DATE_FORMAT(..., 'yyyy-MM')` (`str`)
  - Any unrecognized step is recorded in `unsupported_steps` and marks `status="pending"` (`sql=None`)
    rather than silently skipping transformations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any

DATE_LITERAL_RE = re.compile(r"#date\(\s*(\d{4})\s*,\s*(\d{1,2})\s*,\s*(\d{1,2})\s*\)")
LOCAL_NOW_FILTER_RE = re.compile(
    r"Table\.SelectRows\s*\([^,]+,\s*each\s*\[([^\]]+)\]\s*(<=|<|>=|>|=)\s*Date\.From\s*\(\s*DateTime\.LocalNow\s*\(\s*\)\s*\)\s*\)",
    re.IGNORECASE,
)
ADD_COLUMN_RE = re.compile(
    r'Table\.AddColumn\s*\(\s*[^,]+,\s*"([^"]+)"\s*,\s*each\s*(.+?)(?:,\s*(Int64\.Type|type\s+date|type\s+text|type\s+number|type\s+integer))?\s*\)',
    re.IGNORECASE,
)


@dataclass
class DerivedColumnSpec:
    name: str
    kind: str  # year | month | day | quarter | start_of_month | to_text
    source_col: str
    fmt: str | None = None
    data_type: str = "string"  # int | date | string


@dataclass
class PowerQueryCalendarPlan:
    status: str  # translated | pending
    uses_dynamic_local_now: bool
    sql: str | None
    date_column: str = "Date"
    start_date: date | None = None
    end_date: date | None = None
    local_now_operator: str | None = None
    local_now_operators: list[str] = field(default_factory=list)
    derived_columns: list[DerivedColumnSpec] = field(default_factory=list)
    unsupported_steps: list[str] = field(default_factory=list)
    diagnostics: list[str] = field(default_factory=list)


def _extract_let_steps(m_code: str) -> list[tuple[str, str]]:
    m = re.search(r"\blet\b(.*)\bin\b", m_code, re.IGNORECASE | re.DOTALL)
    body = m.group(1) if m else m_code
    steps: list[tuple[str, str]] = []
    for raw_line in body.splitlines():
        line = raw_line.strip().rstrip(",")
        if not line or line.startswith("//"):
            continue
        if "=" in line:
            lhs, rhs = line.split("=", 1)
            steps.append((lhs.strip(), rhs.strip()))
    return steps


def _parse_derived_expr(col_name: str, expr: str, m_type: str | None) -> DerivedColumnSpec | None:
    s = expr.strip()
    patterns: list[tuple[str, str, str]] = [
        (r"Date\.Year\s*\(\s*\[([^\]]+)\]\s*\)", "year", "int"),
        (r"Date\.Month\s*\(\s*\[([^\]]+)\]\s*\)", "month", "int"),
        (r"Date\.Day\s*\(\s*\[([^\]]+)\]\s*\)", "day", "int"),
        (r"Date\.QuarterOfYear\s*\(\s*\[([^\]]+)\]\s*\)", "quarter", "int"),
        (r"Date\.StartOfMonth\s*\(\s*\[([^\]]+)\]\s*\)", "start_of_month", "date"),
    ]
    for pat, kind, dtype in patterns:
        m = re.fullmatch(pat, s, re.IGNORECASE)
        if m:
            return DerivedColumnSpec(name=col_name, kind=kind, source_col=m.group(1), data_type=dtype)

    m_txt = re.fullmatch(r'Date\.ToText\s*\(\s*\[([^\]]+)\]\s*,\s*"([^"]+)"\s*\)', s, re.IGNORECASE)
    if m_txt:
        return DerivedColumnSpec(
            name=col_name,
            kind="to_text",
            source_col=m_txt.group(1),
            fmt=m_txt.group(2),
            data_type="string",
        )
    return None


def compile_powerquery_calendar(m_code: str) -> PowerQueryCalendarPlan:
    """Parse a Power Query M calendar script and compile it to Databricks SQL."""
    steps = _extract_let_steps(m_code)
    date_vars: dict[str, date] = {}
    int_vars: dict[str, int] = {}
    start_date: date | None = None
    end_date: date | None = None
    date_col = "Date"
    uses_local_now = False
    local_now_ops: list[str] = []
    derived: list[DerivedColumnSpec] = []
    unsupported: list[str] = []
    diagnostics: list[str] = []

    for step_name, rhs in steps:
        m_date = DATE_LITERAL_RE.fullmatch(rhs)
        if m_date:
            d = date(int(m_date.group(1)), int(m_date.group(2)), int(m_date.group(3)))
            date_vars[step_name] = d
            continue

        m_dur = re.fullmatch(r"Duration\.Days\s*\(\s*([A-Za-z0-9_]+)\s*-\s*([A-Za-z0-9_]+)\s*\)\s*\+\s*1", rhs)
        if m_dur and m_dur.group(1) in date_vars and m_dur.group(2) in date_vars:
            int_vars[step_name] = (date_vars[m_dur.group(1)] - date_vars[m_dur.group(2)]).days + 1
            continue

        if rhs.startswith("List.Dates"):
            m_ld = re.fullmatch(
                r"List\.Dates\s*\(\s*([^,]+),\s*([^,]+),\s*#duration\(\s*1\s*,\s*0\s*,\s*0\s*,\s*0\s*\)\s*\)",
                rhs,
            )
            if m_ld:
                s_tok = m_ld.group(1).strip()
                c_tok = m_ld.group(2).strip()
                parsed_start: date | None = None
                if s_tok in date_vars:
                    parsed_start = date_vars[s_tok]
                elif DATE_LITERAL_RE.fullmatch(s_tok):
                    md = DATE_LITERAL_RE.fullmatch(s_tok)
                    assert md is not None
                    parsed_start = date(int(md.group(1)), int(md.group(2)), int(md.group(3)))
                count_val = int_vars.get(c_tok) if c_tok in int_vars else (int(c_tok) if c_tok.isdigit() else None)
                if parsed_start is not None and count_val is not None and count_val > 0:
                    start_date = parsed_start
                    end_date = parsed_start + timedelta(days=count_val - 1)
                    continue
            unsupported.append(f"{step_name}: {rhs}")
            continue

        if rhs.startswith("Table.FromList"):
            m_col = re.search(r'\{\s*"([^"]+)"\s*\}', rhs)
            if m_col:
                date_col = m_col.group(1)
                continue
            unsupported.append(f"{step_name}: {rhs}")
            continue

        if re.fullmatch(r"Table\.TransformColumnTypes\s*\(.+\)", rhs, re.IGNORECASE):
            continue

        m_sel = LOCAL_NOW_FILTER_RE.fullmatch(rhs)
        if m_sel:
            date_col = m_sel.group(1)
            local_now_ops.append(m_sel.group(2))
            uses_local_now = True
            continue

        m_add = ADD_COLUMN_RE.fullmatch(rhs)
        if m_add:
            spec = _parse_derived_expr(m_add.group(1), m_add.group(2), m_add.group(3))
            if spec is not None:
                derived.append(spec)
                continue
            unsupported.append(f"{step_name}: {rhs}")
            continue

        unsupported.append(f"{step_name}: {rhs}")

    local_now_op = local_now_ops[-1] if local_now_ops else None

    if unsupported or start_date is None or end_date is None:
        if start_date is None or end_date is None:
            diagnostics.append("Could not determine calendar date bounds from Power Query M steps.")
        if unsupported:
            diagnostics.append(f"Found {len(unsupported)} unsupported Power Query M step(s).")
        return PowerQueryCalendarPlan(
            status="pending",
            uses_dynamic_local_now=uses_local_now,
            sql=None,
            date_column=date_col,
            start_date=start_date,
            end_date=end_date,
            local_now_operator=local_now_op,
            local_now_operators=local_now_ops,
            derived_columns=derived,
            unsupported_steps=unsupported,
            diagnostics=diagnostics,
        )

    projections = [f"cal_date AS `{date_col}`"]
    for col in derived:
        if col.kind == "year":
            projections.append(f"YEAR(cal_date) AS `{col.name}`")
        elif col.kind == "month":
            projections.append(f"MONTH(cal_date) AS `{col.name}`")
        elif col.kind == "day":
            projections.append(f"DAY(cal_date) AS `{col.name}`")
        elif col.kind == "quarter":
            projections.append(f"QUARTER(cal_date) AS `{col.name}`")
        elif col.kind == "start_of_month":
            projections.append(f"DATE_TRUNC('MONTH', cal_date) AS `{col.name}`")
        elif col.kind == "to_text":
            projections.append(f"DATE_FORMAT(cal_date, '{col.fmt}') AS `{col.name}`")

    where_line = (
        "\nWHERE " + " AND ".join(f"cal_date {op} CURRENT_DATE()" for op in local_now_ops)
        if uses_local_now and local_now_ops
        else ""
    )
    sql = (
        "WITH raw_dates AS (\n"
        f"  SELECT EXPLODE(SEQUENCE(DATE '{start_date.isoformat()}', DATE '{end_date.isoformat()}', INTERVAL 1 DAY)) AS cal_date\n"
        ")\n"
        "SELECT\n  "
        + ",\n  ".join(projections)
        + "\nFROM raw_dates"
        + where_line
    )
    return PowerQueryCalendarPlan(
        status="translated",
        uses_dynamic_local_now=uses_local_now,
        sql=sql,
        date_column=date_col,
        start_date=start_date,
        end_date=end_date,
        local_now_operator=local_now_op,
        local_now_operators=local_now_ops,
        derived_columns=derived,
        unsupported_steps=[],
        diagnostics=[],
    )


def _format_m_date(d: date, fmt: str) -> str:
    py_fmt = (
        fmt.replace("yyyy", "%Y")
        .replace("MM", "%m")
        .replace("dd", "%d")
    )
    return d.strftime(py_fmt)


def evaluate_powerquery_calendar(
    m_code: str,
    reference_now: datetime | date | None = None,
) -> list[dict[str, Any]]:
    """Evaluate a supported Power Query M calendar dynamically using `reference_now`."""
    plan = compile_powerquery_calendar(m_code)
    if plan.status != "translated" or plan.start_date is None or plan.end_date is None:
        raise ValueError(f"Cannot evaluate pending Power Query M calendar: {plan.unsupported_steps or plan.diagnostics}")

    if reference_now is None:
        today = datetime.now(UTC).date()
    elif isinstance(reference_now, datetime):
        today = reference_now.date()
    else:
        today = reference_now

    rows: list[dict[str, Any]] = []
    cur = plan.start_date
    ops_to_apply = plan.local_now_operators or ([plan.local_now_operator] if plan.local_now_operator else [])
    while cur <= plan.end_date:
        include = True
        if plan.uses_dynamic_local_now and ops_to_apply:
            for op in ops_to_apply:
                if op == "<=" and not (cur <= today):
                    include = False
                    break
                if op == "<" and not (cur < today):
                    include = False
                    break
                if op == ">=" and not (cur >= today):
                    include = False
                    break
                if op == ">" and not (cur > today):
                    include = False
                    break
                if op == "=" and cur != today:
                    include = False
                    break
        if include:
            row: dict[str, Any] = {plan.date_column: cur}
            for col in plan.derived_columns:
                if col.kind == "year":
                    row[col.name] = int(cur.year)
                elif col.kind == "month":
                    row[col.name] = int(cur.month)
                elif col.kind == "day":
                    row[col.name] = int(cur.day)
                elif col.kind == "quarter":
                    row[col.name] = int((cur.month - 1) // 3 + 1)
                elif col.kind == "start_of_month":
                    row[col.name] = date(cur.year, cur.month, 1)
                elif col.kind == "to_text":
                    row[col.name] = _format_m_date(cur, col.fmt or "yyyy-MM-dd")
            rows.append(row)
        cur += timedelta(days=1)
    return rows
