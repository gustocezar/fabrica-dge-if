#!/usr/bin/env python3
"""End-to-End Power BI Migration Readiness Orchestrator (v5.4.0).

Chains ALL 3 hardening blocks (P0 + P1 + P1/P2) over any `.pbit` / `.pbix` artifact:
  1. Block 1 (P0): Streaming SHA-256 `source_manifest` + exact relationship inventory +
                   structured filter context + bookmarks separated from pages.
  2. Block 2 (P1): Multi-table DAX translation (`VAR`/virtual tables, M:N & bidirectional
                   diagnostics), strict report-to-model reference validation (zero fuzzy
                   substitution), typed lineage graph, and unified anti-false-positive
                   homologation coverage matrix.
  3. Block 3 (P1/P2): Combinable multi-slicer HTML/TSX controls, bookmark state toggles,
                      hierarchical matrix preview with honest missing-`dados.json` guard,
                      hash-traceable UTF-8 revision `index.html` (zero `file://` links),
                      and anti-mojibake verification.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from databricks_factory.powerbi.bookmark_controller import (
    BookmarkDefinition,
    PageStateController,
    VisualVisibilitySpec,
    render_bookmark_controls_html,
    render_bookmark_controls_tsx,
)
from databricks_factory.powerbi.data_binder import bind_consulted_data
from databricks_factory.powerbi.dax_assisted_planner import build_assisted_plans_for_translations
from databricks_factory.powerbi.dax_translator import (
    Relationship,
    SemanticModel,
    TableSchema,
    VisualContext,
    translate_dax_measure,
)
from databricks_factory.powerbi.echarts_codegen import render_echarts_dashboard_tsx
from databricks_factory.powerbi.homologation_taxonomy import (
    HomologationInput,
    build_coverage_matrix,
)
from databricks_factory.powerbi.interactive_filters import (
    DateRangeFilter,
    InteractiveFilterState,
    SlicerDefinition,
    render_interactive_filter_bar_html,
    render_interactive_filter_bar_tsx,
)
from databricks_factory.powerbi.layout_context import (
    extract_bookmarks_and_layout_metadata,
    extract_structured_filter_context,
)
from databricks_factory.powerbi.lineage_validator import (
    ReportReference,
    build_typed_lineage_graph,
    validate_report_references,
)
from databricks_factory.powerbi.matrix_pagination import (
    build_hierarchical_matrix,
    evaluate_data_readiness,
    render_matrix_html,
)
from databricks_factory.powerbi.powerquery_uc_mapper import suggest_uc_mappings_from_archive
from databricks_factory.powerbi.preview_server import (
    RevisionEntry,
    build_revision_index_html,
    validate_utf8_no_mojibake,
)
from databricks_factory.powerbi.provenance import build_source_manifest


def _decode_utf16_bytes(raw: bytes) -> str:
    return raw.decode("utf-16" if raw.startswith(b"\xff\xfe") else "utf-16-le")


def _extract_model_and_refs(pbit_path: Path) -> tuple[SemanticModel, list[ReportReference], dict[str, Any]]:
    tables: dict[str, TableSchema] = {}
    relationships: list[Relationship] = []
    references: list[ReportReference] = []
    layout_meta: dict[str, Any] = {"pages": [], "bookmarks": [], "filter_context": {}}

    with zipfile.ZipFile(pbit_path, "r") as zf:
        names = set(zf.namelist())
        if "DataModelSchema" in names:
            schema = json.loads(_decode_utf16_bytes(zf.read("DataModelSchema")))
            model_obj = schema.get("model", {})
            for tbl in model_obj.get("tables", []):
                tname = str(tbl.get("name", ""))
                cols = [str(c.get("name", "")) for c in tbl.get("columns", []) if c.get("name")]
                measures: dict[str, str] = {}
                for m in tbl.get("measures", []):
                    mname = str(m.get("name", ""))
                    mexpr = m.get("expression", "")
                    if isinstance(mexpr, list):
                        mexpr = "\n".join(str(x) for x in mexpr)
                    if mname:
                        measures[mname] = str(mexpr)
                kind = "physical_table"
                if tbl.get("partitions") and any(
                    str(p.get("source", {}).get("type", "")).lower() == "calculated"
                    for p in tbl.get("partitions", [])
                ):
                    kind = "calculated_table"
                tables[tname] = TableSchema(name=tname, kind=kind, columns=cols, measures=measures)

            for rel in model_obj.get("relationships", []):
                fcard = str(rel.get("fromCardinality", "many")).lower()
                tcard = str(rel.get("toCardinality", "one")).lower()
                cardinality = f"{fcard}_to_{tcard}"
                xf = str(rel.get("crossFilteringBehavior", "oneDirection")).lower()
                cross = "both_directions" if "both" in xf else "one_direction"
                relationships.append(
                    Relationship(
                        from_table=str(rel.get("fromTable", "")),
                        from_column=str(rel.get("fromColumn", "")),
                        to_table=str(rel.get("toTable", "")),
                        to_column=str(rel.get("toColumn", "")),
                        is_active=bool(rel.get("isActive", True)),
                        cardinality=cardinality,
                        cross_filtering=cross,
                    )
                )

        layout_meta["filter_context"] = extract_structured_filter_context(zf)
        bm_meta = extract_bookmarks_and_layout_metadata(zf)
        layout_meta["pages"] = bm_meta.get("pages", [])
        layout_meta["bookmarks"] = bm_meta.get("bookmarks", [])

        if "Report/Layout" in names:
            layout = json.loads(_decode_utf16_bytes(zf.read("Report/Layout")))
            for sec in layout.get("sections", []):
                page_name = str(sec.get("displayName") or sec.get("name") or "Page")
                for vc in sec.get("visualContainers", []):
                    raw_cfg = vc.get("config", "{}")
                    cfg = json.loads(raw_cfg) if isinstance(raw_cfg, str) else (raw_cfg or {})
                    sv = cfg.get("singleVisual", {})
                    vtype = str(sv.get("visualType") or "visual")
                    vid = str(cfg.get("name") or "vis_unknown")
                    pq = sv.get("prototypeQuery", {})
                    alias_map = {str(f.get("Name", "")): str(f.get("Entity", "")) for f in pq.get("From", [])}
                    for sel in pq.get("Select", []):
                        if "Measure" in sel:
                            src = sel["Measure"].get("Expression", {}).get("SourceRef", {})
                            ent = str(src.get("Entity") or alias_map.get(str(src.get("Source", "")), ""))
                            prop = str(sel["Measure"].get("Property", ""))
                            if ent and prop:
                                references.append(
                                    ReportReference(
                                        page=page_name,
                                        visual_id=vid,
                                        visual_type=vtype,
                                        table=ent,
                                        field=prop,
                                        kind="measure",
                                    )
                                )
                        elif "Column" in sel:
                            src = sel["Column"].get("Expression", {}).get("SourceRef", {})
                            ent = str(src.get("Entity") or alias_map.get(str(src.get("Source", "")), ""))
                            prop = str(sel["Column"].get("Property", ""))
                            if ent and prop:
                                references.append(
                                    ReportReference(
                                        page=page_name,
                                        visual_id=vid,
                                        visual_type=vtype,
                                        table=ent,
                                        field=prop,
                                        kind="column",
                                    )
                                )

    return SemanticModel(tables=tables, relationships=relationships), references, layout_meta


def run_migration_pipeline(
    artifact_path: str | Path,
    out_dir: str | Path,
    *,
    dados_json_path: str | Path | None = None,
    framework_version: str = "v5.4.0",
) -> dict[str, Any]:
    """Execute full P0+P1+P2 migration readiness pipeline and emit traceable UTF-8 preview bundle."""
    src_path = Path(artifact_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    # 1. Block 1 (P0): Provenance + Layout/Bookmarks
    manifest = build_source_manifest(src_path)
    model, references, layout_meta = _extract_model_and_refs(src_path)

    # 2. Block 2 (P1): DAX translation + Reference validation + Typed lineage + Homologation matrix
    dax_translations: dict[str, dict[str, Any]] = {}
    for tbl in model.tables.values():
        for mname, mexpr in tbl.measures.items():
            tr = translate_dax_measure(mname, mexpr, model, visual_context=VisualContext(visual_id=f"m_{mname}"))
            dax_translations[mname] = {
                "table": tbl.name,
                "dax": mexpr,
                "translation_status": tr.translation_status,
                "sql": tr.sql,
                "resolved_symbols": tr.resolved_symbols,
                "diagnostics": [
                    {"code": d.code, "severity": d.severity, "message": d.message}
                    for d in tr.diagnostics
                ],
            }

    # v6.1.0: Assisted Power Query (M) -> Unity Catalog source suggestions (never auto-confirmed)
    uc_source_suggestions = suggest_uc_mappings_from_archive(src_path)
    (out / "uc_source_suggestions.json").write_text(
        json.dumps(uc_source_suggestions, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # v6.1.0: Assisted SQL plans for blocked pending DAX measures (keeps pending; requires human approval)
    rel_dicts = [
        {
            "from_table": r.from_table,
            "from_column": r.from_column,
            "to_table": r.to_table,
            "to_column": r.to_column,
            "cardinality": r.cardinality,
        }
        for r in model.relationships
    ]
    dax_assisted_plans = build_assisted_plans_for_translations(dax_translations, relationships=rel_dicts)
    (out / "dax_assisted_plans.json").write_text(
        json.dumps(dax_assisted_plans, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    ref_val = validate_report_references(references, model)
    lineage = build_typed_lineage_graph(references, model, uc_mappings={})

    data_path = Path(dados_json_path) if dados_json_path else (out / "dados.json")
    data_readiness = evaluate_data_readiness(data_path)

    # v6.1.0: Optional validated binding of consulted dados.json / executor run into 4-theme HTML & React TS
    bind_report: dict[str, Any] | None = None
    if dados_json_path and Path(dados_json_path).exists():
        bind_report = bind_consulted_data(
            dados_json_path,
            out,
            title=f"Dashboard — {src_path.stem}",
        )

    homologation_inputs: list[HomologationInput] = []
    for ref in references:
        if ref.kind != "measure":
            continue
        t_stat = dax_translations.get(ref.field, {}).get("translation_status", "pending")
        v_lin = lineage.visuals.get(ref.visual_id)
        homologation_inputs.append(
            HomologationInput(
                page=ref.page,
                visual_id=ref.visual_id,
                measure=ref.field,
                translation_status=t_stat,
                executed_rows_persisted=bool(data_readiness["has_consulted_data"]),
                target_value=None,
                desktop_reference_value=None,
                filter_context_equivalent=False,
                lineage_all_confirmed=bool(v_lin and v_lin.can_homologate),
            )
        )
    coverage_matrix = build_coverage_matrix(homologation_inputs)

    # 3. Block 3 (P1/P2): Interactive HTML/TSX + Hierarchical Matrix + Hash Revision Index + Anti-Mojibake
    consulted_rows: list[dict[str, Any]] = []
    if data_readiness["has_consulted_data"]:
        try:
            raw_payload = json.loads(data_path.read_text(encoding="utf-8"))
            raw_rows = raw_payload.get("rows", []) if isinstance(raw_payload, dict) else raw_payload
            if isinstance(raw_rows, list):
                consulted_rows = [r for r in raw_rows if isinstance(r, dict)]
        except (OSError, json.JSONDecodeError):
            consulted_rows = []

    slicers: list[SlicerDefinition] = []
    if consulted_rows:
        seen_fields: set[str] = set()
        for idx, ref in enumerate(references, start=1):
            if ref.visual_type.lower() != "slicer" or ref.field in seen_fields:
                continue
            opts = sorted({str(r[ref.field]) for r in consulted_rows if r.get(ref.field) not in (None, "")})
            if opts:
                seen_fields.add(ref.field)
                slicers.append(
                    SlicerDefinition(
                        slicer_id=f"slicer_{idx}",
                        field=ref.field,
                        label=ref.field,
                        options=opts,
                    )
                )

    detected_date_filter: DateRangeFilter | None = None
    if consulted_rows:
        for col_name in consulted_rows[0]:
            parsed_dates: list[date] = []
            for r in consulted_rows:
                raw_v = r.get(col_name)
                if isinstance(raw_v, str) and len(raw_v) >= 10:
                    try:
                        parsed_dates.append(date.fromisoformat(raw_v[:10]))
                    except ValueError:
                        parsed_dates = []
                        break
            if parsed_dates:
                detected_date_filter = DateRangeFilter(
                    field=str(col_name),
                    initial_start=min(parsed_dates),
                    initial_end=max(parsed_dates),
                )
                break

    filter_state = InteractiveFilterState(
        slicers=slicers,
        date_filter=detected_date_filter,
    )

    page_names = [str(p.get("displayName") or p.get("id") or "Página 1") for p in layout_meta.get("pages", [])] or [
        "Página 1"
    ]
    bm_defs = [
        BookmarkDefinition(
            bookmark_id=str(b.get("id") or b.get("name") or f"bm_{idx}"),
            display_name=str(b.get("displayName") or b.get("name") or f"Estado {idx}"),
            target_page=page_names[0],
        )
        for idx, b in enumerate(layout_meta.get("bookmarks", []), start=1)
    ]
    page_ctrl = PageStateController(
        pages=page_names,
        active_page=page_names[0],
        visuals=[VisualVisibilitySpec(visual_id=r.visual_id, page=r.page) for r in references],
        bookmarks=bm_defs,
    )

    matrix_html = render_matrix_html(
        build_hierarchical_matrix([], hierarchy_cols=["region"], value_cols=["net_amount"]),
        data_readiness=data_readiness,
    )
    replica_html = f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <title>Pré-visualização Power BI — {html.escape(src_path.name)}</title>
</head>
<body>
  <h1>{html.escape(src_path.name)} ({html.escape(framework_version)})</h1>
  <p>SHA-256: <code>{html.escape(manifest['sha256'][:12])}</code> · Páginas originais: {len(page_names)} · Bookmarks (controles de estado): {len(bm_defs)}</p>
  {render_interactive_filter_bar_html(filter_state)}
  {render_bookmark_controls_html(page_ctrl)}
  {matrix_html}
</body>
</html>
"""
    (out / "replica_preview.html").write_text(replica_html, encoding="utf-8")

    tsx_code = (
        render_interactive_filter_bar_tsx(filter_state)
        + "\n\n"
        + render_bookmark_controls_tsx(page_ctrl)
    )
    (out / "InteractiveControls.tsx").write_text(tsx_code, encoding="utf-8")

    echarts_tsx = render_echarts_dashboard_tsx(
        src_path.stem,
        source_sha256=manifest["sha256"],
        measures=sorted(dax_translations.keys()),
        has_consulted_data=bool(data_readiness["has_consulted_data"]),
        framework_version=framework_version,
    )
    (out / "EChartsDashboard.tsx").write_text(echarts_tsx, encoding="utf-8")

    overall_state = (
        "HOMOLOGATED"
        if coverage_matrix["all_homologated"]
        else ("EXECUTED" if data_readiness["has_consulted_data"] else "TRANSLATED")
    )
    build_revision_index_html(
        [
            RevisionEntry(
                title=src_path.stem,
                relative_href="replica_preview.html",
                source_file=src_path.name,
                source_sha256=manifest["sha256"],
                generated_at=datetime.now(UTC).isoformat(),
                framework_version=framework_version,
                has_consulted_data=bool(data_readiness["has_consulted_data"]),
                homologation_state=overall_state,
            )
        ],
        out,
    )

    utf8_validation = validate_utf8_no_mojibake(out)
    measures_count = len(dax_translations)
    failure_reasons: list[str] = []
    if measures_count == 0:
        failure_reasons.append(
            "Nenhuma medida foi lida do modelo (artefato sem DataModelSchema legível ou modelo vazio)."
        )
    if not ref_val.ok:
        failure_reasons.append(
            f"Encontradas {len(ref_val.issues)} referência(s) inválida(s) no relatório."
        )
    if not utf8_validation["ok"]:
        failure_reasons.append("Falha na validação UTF-8 / mojibake nos artefatos gerados.")

    pipeline_ok = bool(utf8_validation["ok"] and measures_count > 0 and ref_val.ok)
    report: dict[str, Any] = {
        "ok": pipeline_ok,
        "failure_reasons": failure_reasons,
        "framework_version": framework_version,
        "source_manifest": manifest,
        "layout_summary": {
            "pages_count": len(layout_meta.get("pages", [])),
            "bookmarks": layout_meta.get("bookmarks", []),
            "filter_context": layout_meta.get("filter_context", {}),
        },
        "dax_translations": dax_translations,
        "uc_source_suggestions": uc_source_suggestions,
        "dax_assisted_plans": dax_assisted_plans,
        "data_binding": bind_report,
        "reference_validation": {
            "ok": ref_val.ok,
            "checked_count": ref_val.checked_count,
            "issues": [
                {
                    "code": i.code,
                    "page": i.page,
                    "visual_id": i.visual_id,
                    "table": i.table,
                    "field": i.field,
                    "message": i.message,
                }
                for i in ref_val.issues
            ],
        },
        "lineage_summary": {
            "edges_count": len(lineage.edges),
            "homologatable_visuals": sum(1 for v in lineage.visuals.values() if v.can_homologate),
            "total_visuals": len(lineage.visuals),
        },
        "data_readiness": data_readiness,
        "coverage_matrix": coverage_matrix,
        "utf8_validation": utf8_validation,
    }
    (out / "migration_readiness_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="End-to-End Power BI Migration Readiness Orchestrator (v5.4.0)")
    parser.add_argument("--input", required=True, help="Path to source .pbit or .pbix file")
    parser.add_argument("--out-dir", required=True, help="Output directory for traceable UTF-8 preview bundle")
    parser.add_argument("--dados-json", default=None, help="Optional path to consulted Databricks dados.json")
    parser.add_argument("--framework-version", default="v5.4.0")
    args = parser.parse_args()

    report = run_migration_pipeline(
        args.input,
        args.out_dir,
        dados_json_path=args.dados_json,
        framework_version=args.framework_version,
    )
    print(json.dumps({"ok": report["ok"], "out_dir": args.out_dir, "coverage_matrix": report["coverage_matrix"]}, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
