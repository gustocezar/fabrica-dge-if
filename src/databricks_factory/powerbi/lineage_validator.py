"""Report-to-Model Reference Validator & Typed Lineage Graph (P1.3).

Prevents silent metric corruption from mismatched report/model revisions and unverified lineage:
  - Strictly validates every report reference (`table`, `field`, `kind`) against the `SemanticModel`:
      * Emits `MISSING_TABLE`, `MISSING_COLUMN`, `MISSING_MEASURE` with exact page/visual provenance.
      * NEVER auto-substitutes a missing column with a similarly named column (zero fuzzy guessing
        in `executable_mappings`).
      * Uses `extract_var_bindings` from `dax_translator` so local `VAR` virtual tables inside
        referenced measures are NEVER falsely flagged as missing physical tables.
  - Builds a typed lineage graph (`visual -> measure -> column -> table -> source`) where every
    edge is tagged with `confidence_state` in `{"confirmed", "inferred", "unknown"}`.
  - Explicitly classifies non-Databricks tables (`calculated_dax`, `manual_enter_data`, `external`)
    and enforces the invariant: `can_homologate` is `True` ONLY when every upstream edge is
    `"confirmed"` and backed by a governed source (`databricks_uc`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from databricks_factory.powerbi.dax_translator import (
    SemanticModel,
    _extract_table_col_refs,
    extract_var_bindings,
)

VALID_CONFIDENCE_STATES = {"confirmed", "inferred", "unknown"}


@dataclass
class ReportReference:
    page: str
    visual_id: str
    visual_type: str
    table: str
    field: str
    kind: str = "column"  # column | measure
    role: str = "values"


@dataclass
class ReferenceIssue:
    code: str  # MISSING_TABLE | MISSING_COLUMN | MISSING_MEASURE
    page: str
    visual_id: str
    visual_type: str
    table: str
    field: str
    kind: str
    message: str


@dataclass
class ReferenceValidationResult:
    ok: bool
    issues: list[ReferenceIssue] = field(default_factory=list)
    executable_mappings: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)
    checked_count: int = 0


@dataclass
class SourceOriginMapping:
    table: str
    origin_kind: str  # databricks_uc | calculated_dax | manual_enter_data | external | unknown
    source_identifier: str
    confidence_state: str = "confirmed"  # confirmed | inferred | unknown


@dataclass
class LineageEdge:
    source: str
    target: str
    relation: str  # visual_uses_measure | visual_uses_column | measure_uses_column | column_in_table | table_from_source
    confidence_state: str  # confirmed | inferred | unknown


@dataclass
class VisualLineageSummary:
    visual_id: str
    page: str
    can_homologate: bool
    confidence_states_present: set[str] = field(default_factory=set)
    upstream_tables: list[str] = field(default_factory=list)
    non_databricks_tables: list[str] = field(default_factory=list)


@dataclass
class TypedLineageGraph:
    edges: list[LineageEdge] = field(default_factory=list)
    visuals: dict[str, VisualLineageSummary] = field(default_factory=dict)
    table_origins: dict[str, SourceOriginMapping] = field(default_factory=dict)


def _validate_measure_body_references(
    dax_expr: str,
    model: SemanticModel,
    ref: ReportReference,
    issues: list[ReferenceIssue],
) -> None:
    var_bindings, _ = extract_var_bindings(dax_expr)
    local_var_names = set(var_bindings.keys())
    for tname, cname in _extract_table_col_refs(dax_expr):
        if tname in local_var_names:
            continue
        if tname not in model.tables:
            issues.append(
                ReferenceIssue(
                    code="MISSING_TABLE",
                    page=ref.page,
                    visual_id=ref.visual_id,
                    visual_type=ref.visual_type,
                    table=tname,
                    field=cname,
                    kind="column",
                    message=f"Measure '{ref.field}' references unknown table '{tname}'.",
                )
            )
            continue
        tbl = model.tables[tname]
        if cname not in tbl.columns and cname not in tbl.measures:
            issues.append(
                ReferenceIssue(
                    code="MISSING_COLUMN",
                    page=ref.page,
                    visual_id=ref.visual_id,
                    visual_type=ref.visual_type,
                    table=tname,
                    field=cname,
                    kind="column",
                    message=f"Measure '{ref.field}' references missing column '{tname}[{cname}]'.",
                )
            )


def validate_report_references(
    references: list[ReportReference],
    model: SemanticModel,
) -> ReferenceValidationResult:
    """Strictly validate report visual references against a semantic model (zero fuzzy substitution)."""
    issues: list[ReferenceIssue] = []
    executable: dict[tuple[str, str], dict[str, Any]] = {}

    for ref in references:
        if ref.table not in model.tables:
            issues.append(
                ReferenceIssue(
                    code="MISSING_TABLE",
                    page=ref.page,
                    visual_id=ref.visual_id,
                    visual_type=ref.visual_type,
                    table=ref.table,
                    field=ref.field,
                    kind=ref.kind,
                    message=f"Table '{ref.table}' referenced by visual '{ref.visual_id}' is absent from model.",
                )
            )
            continue

        tbl = model.tables[ref.table]
        if ref.kind == "measure":
            if ref.field not in tbl.measures:
                issues.append(
                    ReferenceIssue(
                        code="MISSING_MEASURE",
                        page=ref.page,
                        visual_id=ref.visual_id,
                        visual_type=ref.visual_type,
                        table=ref.table,
                        field=ref.field,
                        kind=ref.kind,
                        message=f"Measure '{ref.table}[{ref.field}]' is absent from model; auto-substitution forbidden.",
                    )
                )
                continue
            before_count = len(issues)
            _validate_measure_body_references(tbl.measures[ref.field], model, ref, issues)
            if len(issues) == before_count:
                executable[(ref.table, ref.field)] = {
                    "kind": "measure",
                    "table": ref.table,
                    "field": ref.field,
                    "confirmed": True,
                }
        else:
            if ref.field not in tbl.columns:
                issues.append(
                    ReferenceIssue(
                        code="MISSING_COLUMN",
                        page=ref.page,
                        visual_id=ref.visual_id,
                        visual_type=ref.visual_type,
                        table=ref.table,
                        field=ref.field,
                        kind=ref.kind,
                        message=f"Column '{ref.table}[{ref.field}]' is absent from model; auto-substitution forbidden.",
                    )
                )
                continue
            executable[(ref.table, ref.field)] = {
                "kind": "column",
                "table": ref.table,
                "field": ref.field,
                "confirmed": True,
            }

    return ReferenceValidationResult(
        ok=len(issues) == 0,
        issues=issues,
        executable_mappings=executable,
        checked_count=len(references),
    )


def _resolve_table_origin(
    table_name: str,
    model: SemanticModel,
    uc_mappings: dict[str, SourceOriginMapping],
) -> SourceOriginMapping:
    if table_name in uc_mappings:
        mapping = uc_mappings[table_name]
        state = mapping.confidence_state if mapping.confidence_state in VALID_CONFIDENCE_STATES else "unknown"
        return SourceOriginMapping(
            table=table_name,
            origin_kind=mapping.origin_kind,
            source_identifier=mapping.source_identifier,
            confidence_state=state,
        )
    tbl = model.tables.get(table_name)
    if tbl is not None:
        if tbl.kind == "calculated_table":
            return SourceOriginMapping(
                table=table_name,
                origin_kind="calculated_dax",
                source_identifier=f"powerbi_dax://{table_name}",
                confidence_state="confirmed",
            )
        if tbl.kind in ("manual_table", "parameter_table"):
            return SourceOriginMapping(
                table=table_name,
                origin_kind="manual_enter_data",
                source_identifier=f"powerbi_manual://{table_name}",
                confidence_state="confirmed",
            )
    return SourceOriginMapping(
        table=table_name,
        origin_kind="unknown",
        source_identifier=f"unknown://{table_name}",
        confidence_state="unknown",
    )


def build_typed_lineage_graph(
    references: list[ReportReference],
    model: SemanticModel,
    uc_mappings: dict[str, SourceOriginMapping],
) -> TypedLineageGraph:
    """Build full typed lineage graph (`visual -> measure -> column -> table -> source`)."""
    edges: list[LineageEdge] = []
    seen_edges: set[tuple[str, str, str, str]] = set()
    table_origins: dict[str, SourceOriginMapping] = {}

    def _add_edge(src: str, dst: str, rel: str, state: str) -> None:
        key = (src, dst, rel, state)
        if key not in seen_edges:
            seen_edges.add(key)
            edges.append(LineageEdge(source=src, target=dst, relation=rel, confidence_state=state))

    for tname in model.tables:
        table_origins[tname] = _resolve_table_origin(tname, model, uc_mappings)

    visual_refs_map: dict[str, list[ReportReference]] = {}
    for ref in references:
        visual_refs_map.setdefault(ref.visual_id, []).append(ref)

    visuals: dict[str, VisualLineageSummary] = {}
    for vid, vrefs in visual_refs_map.items():
        states_present: set[str] = set()
        upstream_tables: set[str] = set()
        non_dbx_tables: set[str] = set()
        page = vrefs[0].page

        for ref in vrefs:
            v_node = f"visual:{vid}"
            if ref.table not in model.tables:
                _add_edge(v_node, f"missing:{ref.table}.{ref.field}", "visual_uses_column", "unknown")
                states_present.add("unknown")
                continue

            tbl = model.tables[ref.table]
            if ref.kind == "measure" and ref.field in tbl.measures:
                m_node = f"measure:{ref.table}.{ref.field}"
                _add_edge(v_node, m_node, "visual_uses_measure", "confirmed")
                states_present.add("confirmed")

                dax = tbl.measures[ref.field]
                var_bindings, _ = extract_var_bindings(dax)
                var_names = set(var_bindings.keys())
                col_refs = _extract_table_col_refs(dax)
                if not col_refs:
                    states_present.add("unknown")
                for rt, rc in col_refs:
                    if rt in var_names:
                        continue
                    c_node = f"column:{rt}.{rc}"
                    t_node = f"table:{rt}"
                    col_state = "confirmed" if (rt in model.tables and rc in model.tables[rt].columns) else "unknown"
                    _add_edge(m_node, c_node, "measure_uses_column", col_state)
                    _add_edge(c_node, t_node, "column_in_table", col_state)
                    states_present.add(col_state)
                    upstream_tables.add(rt)
            else:
                c_node = f"column:{ref.table}.{ref.field}"
                t_node = f"table:{ref.table}"
                col_state = "confirmed" if ref.field in tbl.columns else "unknown"
                _add_edge(v_node, c_node, "visual_uses_column", col_state)
                _add_edge(c_node, t_node, "column_in_table", col_state)
                states_present.add(col_state)
                upstream_tables.add(ref.table)

        for ut in sorted(upstream_tables):
            origin = table_origins.get(ut) or _resolve_table_origin(ut, model, uc_mappings)
            table_origins[ut] = origin
            _add_edge(f"table:{ut}", origin.source_identifier, "table_from_source", origin.confidence_state)
            states_present.add(origin.confidence_state)
            if origin.origin_kind != "databricks_uc":
                non_dbx_tables.add(ut)

        can_homologate = (
            bool(upstream_tables)
            and states_present == {"confirmed"}
            and len(non_dbx_tables) == 0
        )
        visuals[vid] = VisualLineageSummary(
            visual_id=vid,
            page=page,
            can_homologate=can_homologate,
            confidence_states_present=states_present,
            upstream_tables=sorted(upstream_tables),
            non_databricks_tables=sorted(non_dbx_tables),
        )

    return TypedLineageGraph(edges=edges, visuals=visuals, table_origins=table_origins)
