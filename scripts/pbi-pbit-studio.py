#!/usr/bin/env python3
"""Power BI .pbit / PBIP Local Studio (Python puro, 0 MCP, 0 Power BI Desktop).

Subcomandos:
  - inspect        : Raio-X do .pbit + linhagem Medida -> Visuais + auditoria DAX (--anonymize)
  - add-kpi        : Adiciona medida DAX + cardVisual oficial PBIR (2.15.0) em .pbit e limpa SecurityBindings
  - pbit-to-pbip   : Converte .pbit PBIR moderno em pasta PBIP oficial (TMDL + PBIR) pronta para Git/Web
  - package-pbip   : Empacota projeto PBIP validado em .zip limpo (sem cache .abf) para entrega Desktop
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
import uuid
import zipfile
from collections import Counter
from pathlib import Path

PBIR_PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
PBIR_VISUAL_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.15.0/schema.json"


def _decode_utf16(raw: bytes) -> tuple[str, bool]:
    has_bom = raw.startswith(b"\xff\xfe")
    return raw.decode("utf-16" if has_bom else "utf-16-le"), has_bom


def _encode_utf16(text: str, has_bom: bool) -> bytes:
    return text.encode("utf-16" if has_bom else "utf-16-le")


def _tmdl_quote(name: str) -> str:
    return f"'{name}'" if re.search(r"[\s.%()/-]", name) else name


def _format_dax_expression(expr: str | list[str]) -> str:
    if isinstance(expr, list):
        return "\n".join(expr)
    return str(expr)


def inspect_pbit(pbit_path: Path, anonymize: bool = False) -> dict:
    with zipfile.ZipFile(pbit_path, "r") as z:
        schema_txt, _ = _decode_utf16(z.read("DataModelSchema"))
        schema = json.loads(schema_txt)
        model = schema.get("model", {})
        tables = model.get("tables", [])
        user_tables = [t for t in tables if not t.get("name", "").startswith(("LocalDateTable_", "DateTableTemplate_"))]
        auto_dates = [t for t in tables if t.get("name", "").startswith("LocalDateTable_")]

        t_map = {t["name"]: (f"T{i:02d}" if anonymize else t["name"]) for i, t in enumerate(user_tables, 1)}
        m_map: dict[str, str] = {}
        findings = Counter()
        m_count = 0

        for t in user_tables:
            for m in t.get("measures", []):
                m_count += 1
                m_map[m["name"]] = f"M{m_count:02d}" if anonymize else m["name"]
                expr = _format_dax_expression(m.get("expression", ""))
                clean = re.sub(r'"[^"]*"', '""', expr)
                if re.search(r"(?<![/<>])/(?![/*])", clean):
                    findings["DAX_BARE_DIVIDE"] += 1
                if re.search(r"\bFORMAT\s*\(", clean, re.I):
                    findings["DAX_FORMAT_IN_MEASURE"] += 1
                if not m.get("formatString"):
                    findings["DAX_MISSING_FORMAT_STRING"] += 1

        if auto_dates:
            findings["AUTO_DATETIME_ENABLED_LOCAL_DATE_TABLES"] = len(auto_dates)
        bidir = sum(1 for r in model.get("relationships", []) if r.get("crossFilteringBehavior") == "bothDirections")
        if bidir:
            findings["BIDIRECTIONAL_RELATIONSHIPS"] = bidir

        has_marked_date = any(t.get("dataCategory") == "Time" for t in user_tables)

        measure_usage = Counter()
        visual_types = Counter()
        pages_count = 0
        visuals_count = 0
        for n in sorted(z.namelist()):
            if n.startswith("Report/definition/pages/") and n.endswith("/page.json"):
                pages_count += 1
            elif n.startswith("Report/definition/pages/") and n.endswith("/visual.json"):
                visuals_count += 1
                txt = z.read(n).decode("utf-8-sig")
                vd = json.loads(txt)
                vt = vd.get("visual", {}).get("visualType") or ("visualGroup" if "visualGroup" in vd else "other")
                visual_types[vt] += 1
                for real_m, label_m in m_map.items():
                    if f'"Property": "{real_m}"' in txt or f'"Property":"{real_m}"' in txt:
                        measure_usage[label_m] += 1

        unused = [lbl for lbl in m_map.values() if measure_usage[lbl] == 0]
        return {
            "ok": True,
            "anonymized": anonymize,
            "compatibilityLevel": schema.get("compatibilityLevel"),
            "counts": {
                "user_tables": len(user_tables),
                "auto_date_tables": len(auto_dates),
                "measures": m_count,
                "relationships": len(model.get("relationships", [])),
                "pages": pages_count,
                "visuals": visuals_count,
            },
            "has_marked_date_table": has_marked_date,
            "visual_types": dict(visual_types.most_common()),
            "measures_used": m_count - len(unused),
            "unused_measures": unused,
            "top_used_measures": measure_usage.most_common(10),
            "governance_findings": dict(findings),
        }


def _build_card_visual(
    template_vd: dict | None,
    visual_id: str,
    entity: str,
    measure_name: str,
    title: str,
    x: float,
    y: float,
    z_idx: int,
) -> dict:
    if template_vd:
        vd = copy.deepcopy(template_vd)
        vd.pop("parentGroupName", None)
        vd.pop("filterConfig", None)
        objs = vd.get("visual", {}).get("objects", {})
        for key in list(objs.keys()):
            if key in ("cardImage", "image"):
                objs.pop(key, None)
                continue
            cleaned = []
            for item in objs[key]:
                if item.get("selector") and "metadata" in item["selector"]:
                    item = copy.deepcopy(item)
                    item["selector"] = {"id": "default"}
                cleaned.append(item)
            objs[key] = cleaned
    else:
        vd = {"$schema": PBIR_VISUAL_SCHEMA, "visual": {}}

    vd["name"] = visual_id
    vd["position"] = {"x": x, "y": y, "z": z_idx, "height": 180, "width": 380, "tabOrder": z_idx}
    vis = vd.setdefault("visual", {})
    vis["visualType"] = "cardVisual"
    vis["query"] = {
        "queryState": {
            "Data": {
                "projections": [
                    {
                        "field": {
                            "Measure": {
                                "Expression": {"SourceRef": {"Entity": entity}},
                                "Property": measure_name,
                            }
                        },
                        "queryRef": f"{entity}.{measure_name}",
                        "nativeQueryRef": measure_name,
                    }
                ]
            }
        }
    }
    vco = vis.setdefault("visualContainerObjects", {})
    vco["title"] = [
        {
            "properties": {
                "show": {"expr": {"Literal": {"Value": "true"}}},
                "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
            }
        }
    ]
    return vd


def add_kpi_to_pbit(
    src_pbit: Path,
    out_pbit: Path,
    measure_name: str,
    dax_expression: str,
    format_string: str = "#,##0.00",
    display_folder: str = "99. KPIs_Via_Codigo",
    page_display_name: str = "KPIs_Via_Codigo",
    card_title: str | None = None,
) -> dict:
    out_pbit.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(src_pbit, "r") as zin:
        schema_txt, has_bom = _decode_utf16(zin.read("DataModelSchema"))
        schema = json.loads(schema_txt)
        tables = schema["model"]["tables"]
        measure_table = max(tables, key=lambda t: len(t.get("measures", [])))
        entity = measure_table["name"]
        measures = measure_table.setdefault("measures", [])
        if any(m["name"] == measure_name for m in measures):
            raise ValueError(f"Medida '{measure_name}' já existe no modelo.")

        measures.append({
            "name": measure_name,
            "expression": dax_expression.strip(),
            "formatString": format_string,
            "displayFolder": display_folder,
            "lineageTag": str(uuid.uuid4()),
        })

        template_card = None
        for n in sorted(zin.namelist()):
            if n.endswith("/visual.json"):
                vd = json.loads(zin.read(n).decode("utf-8-sig"))
                if vd.get("visual", {}).get("visualType") == "cardVisual":
                    template_card = vd
                    break

        pages_meta = json.loads(zin.read("Report/definition/pages/pages.json").decode("utf-8-sig"))
        page_slug = re.sub(r"[^a-z0-9]", "", page_display_name.lower())[:16] or "kpicodigo"
        page_id = f"p{page_slug}{uuid.uuid4().hex[:6]}"
        pages_meta.setdefault("pageOrder", []).append(page_id)

        page_json = {
            "$schema": PBIR_PAGE_SCHEMA,
            "name": page_id,
            "displayName": page_display_name,
            "displayOption": "FitToPage",
            "height": 720,
            "width": 1280,
        }
        vis_id = f"c{uuid.uuid4().hex[:19]}"
        vis_json = _build_card_visual(template_card, vis_id, entity, measure_name, card_title or measure_name, 60, 80, 1000)

        ct_xml = zin.read("[Content_Types].xml").decode("utf-8-sig")
        ct_xml = re.sub(r'<Override\s+PartName="/SecurityBindings"[^>]*/>', "", ct_xml)

        with zipfile.ZipFile(out_pbit, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                fn = info.filename
                if fn == "SecurityBindings":
                    continue
                elif fn == "DataModelSchema":
                    zout.writestr(fn, _encode_utf16(json.dumps(schema, ensure_ascii=False), has_bom))
                elif fn == "[Content_Types].xml":
                    zout.writestr(fn, ct_xml.encode("utf-8"))
                elif fn == "Report/definition/pages/pages.json":
                    zout.writestr(fn, json.dumps(pages_meta, indent=2, ensure_ascii=False).encode("utf-8"))
                else:
                    zout.writestr(fn, zin.read(fn))

            zout.writestr(f"Report/definition/pages/{page_id}/page.json", json.dumps(page_json, indent=2, ensure_ascii=False).encode("utf-8"))
            zout.writestr(f"Report/definition/pages/{page_id}/visuals/{vis_id}/visual.json", json.dumps(vis_json, indent=2, ensure_ascii=False).encode("utf-8"))

    return {
        "ok": True,
        "output_pbit": str(out_pbit),
        "measure_added": measure_name,
        "page_id": page_id,
        "visual_id": vis_id,
        "security_bindings_cleaned": True,
    }


def convert_pbit_to_pbip(src_pbit: Path, out_dir: Path, project_name: str = "DashboardProject") -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    sem_dir = out_dir / f"{project_name}.SemanticModel"
    rep_dir = out_dir / f"{project_name}.Report"
    tmdl_dir = sem_dir / "definition"
    tables_dir = tmdl_dir / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    rep_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(src_pbit, "r") as z:
        schema_txt, _ = _decode_utf16(z.read("DataModelSchema"))
        schema = json.loads(schema_txt)
        compat = schema.get("compatibilityLevel", 1606)
        model = schema.get("model", {})

        (out_dir / f"{project_name}.pbip").write_text(
            json.dumps({"version": "1.0", "artifacts": [{"report": {"path": f"{project_name}.Report"}}], "settings": {"enableAutoRecovery": True}}, indent=2) + "\n",
            encoding="utf-8",
        )
        (sem_dir / "definition.pbism").write_text(json.dumps({"version": "4.2", "settings": {}}, indent=2) + "\n", encoding="utf-8")
        (tmdl_dir / "database.tmdl").write_text(f"database\n\tcompatibilityLevel: {compat}\n", encoding="utf-8")
        (tmdl_dir / "model.tmdl").write_text(
            f"model Model\n\tculture: {model.get('culture', 'pt-BR')}\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n",
            encoding="utf-8",
        )

        tables_written = 0
        for t in model.get("tables", []):
            tname = t["name"]
            if tname.startswith(("LocalDateTable_", "DateTableTemplate_")):
                continue
            lines = [f"table {_tmdl_quote(tname)}"]
            if t.get("dataCategory"):
                lines.append(f"\tdataCategory: {t['dataCategory']}")
            lines.append("")
            for m in t.get("measures", []):
                expr = _format_dax_expression(m.get("expression", "")).strip()
                if "\n" in expr:
                    lines.append(f"\tmeasure {_tmdl_quote(m['name'])} =")
                    for el in expr.splitlines():
                        lines.append(f"\t\t\t{el}")
                else:
                    lines.append(f"\tmeasure {_tmdl_quote(m['name'])} = {expr}")
                if m.get("formatString"):
                    lines.append(f'\t\tformatString: "{m["formatString"]}"')
                if m.get("displayFolder"):
                    lines.append(f'\t\tdisplayFolder: "{m["displayFolder"]}"')
                lines.append("")
            for c in t.get("columns", []):
                lines.append(f"\tcolumn {_tmdl_quote(c['name'])}")
                if c.get("dataType"):
                    lines.append(f"\t\tdataType: {c['dataType']}")
                if c.get("sourceColumn"):
                    lines.append(f"\t\tsourceColumn: {c['sourceColumn']}")
                lines.append("")
            for p in t.get("partitions", []):
                src = p.get("source", {})
                stype = src.get("type", "m")
                lines.append(f"\tpartition {_tmdl_quote(p.get('name', tname))} = {stype}")
                if p.get("mode"):
                    lines.append(f"\t\tmode: {p['mode']}")
                p_expr = _format_dax_expression(src.get("expression", "")).strip()
                if p_expr:
                    lines.append("\t\tsource =")
                    for pl in p_expr.splitlines():
                        lines.append(f"\t\t\t{pl}")
                lines.append("")

            safe_fn = re.sub(r"[^A-Za-z0-9_-]+", "_", tname).strip("_") or f"table_{tables_written}"
            (tables_dir / f"{safe_fn}.tmdl").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
            tables_written += 1

        rel_lines = []
        for idx, r in enumerate(model.get("relationships", []), 1):
            rname = r.get("name") or f"rel_{idx}"
            rel_lines.append(f"relationship {_tmdl_quote(rname)}")
            rel_lines.append(f"\tfromColumn: {_tmdl_quote(r['fromTable'])}.{_tmdl_quote(r['fromColumn'])}")
            rel_lines.append(f"\ttoColumn: {_tmdl_quote(r['toTable'])}.{_tmdl_quote(r['toColumn'])}")
            if r.get("crossFilteringBehavior"):
                rel_lines.append(f"\tcrossFilteringBehavior: {r['crossFilteringBehavior']}")
            rel_lines.append("")
        if rel_lines:
            (tmdl_dir / "relationships.tmdl").write_text("\n".join(rel_lines).rstrip() + "\n", encoding="utf-8")

        (rep_dir / "definition.pbir").write_text(
            json.dumps({"version": "4.0", "datasetReference": {"byPath": {"path": f"../{project_name}.SemanticModel"}}}, indent=2) + "\n",
            encoding="utf-8",
        )

        report_files = 0
        for n in z.namelist():
            if n.startswith("Report/"):
                rel = n[len("Report/"):]
                if not rel or rel.endswith("/"):
                    continue
                target = rep_dir / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(n))
                report_files += 1

    return {
        "ok": True,
        "pbip_dir": str(out_dir),
        "pbip_file": str(out_dir / f"{project_name}.pbip"),
        "tables_exported_tmdl": tables_written,
        "report_files_exported": report_files,
    }


def package_pbip_zip(project_dir: Path, out_zip: Path) -> dict:
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    files_packed = 0
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for p in sorted(project_dir.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(project_dir).as_posix()
            if rel.endswith(".abf") or "/.pbi/" in f"/{rel}" or p.name == ".DS_Store":
                continue
            zout.write(p, arcname=f"{project_dir.name}/{rel}")
            files_packed += 1
    return {"ok": True, "output_zip": str(out_zip), "files_packed": files_packed}


def main() -> int:
    parser = argparse.ArgumentParser(description="Power BI .pbit / PBIP Local Studio (Python puro)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect")
    p_ins.add_argument("--input", required=True)
    p_ins.add_argument("--anonymize", action="store_true")

    p_add = sub.add_parser("add-kpi")
    p_add.add_argument("--input", required=True)
    p_add.add_argument("--output", required=True)
    p_add.add_argument("--name", required=True)
    p_add.add_argument("--expression", required=True)
    p_add.add_argument("--format-string", default="#,##0.00")
    p_add.add_argument("--page-name", default="KPIs_Via_Codigo")
    p_add.add_argument("--title", default=None)

    p_conv = sub.add_parser("pbit-to-pbip")
    p_conv.add_argument("--input", required=True)
    p_conv.add_argument("--output-dir", required=True)
    p_conv.add_argument("--project-name", default="DashboardProject")

    p_pkg = sub.add_parser("package-pbip")
    p_pkg.add_argument("--project-dir", required=True)
    p_pkg.add_argument("--output", required=True)

    args = parser.parse_args()
    if args.cmd == "inspect":
        out = inspect_pbit(Path(args.input).resolve(), anonymize=args.anonymize)
    elif args.cmd == "add-kpi":
        out = add_kpi_to_pbit(Path(args.input).resolve(), Path(args.output).resolve(), args.name, args.expression, args.format_string, page_display_name=args.page_name, card_title=args.title)
    elif args.cmd == "pbit-to-pbip":
        out = convert_pbit_to_pbip(Path(args.input).resolve(), Path(args.output_dir).resolve(), args.project_name)
    else:
        out = package_pbip_zip(Path(args.project_dir).resolve(), Path(args.output).resolve())

    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
