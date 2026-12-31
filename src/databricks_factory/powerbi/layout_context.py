"""P0.2 — Extração estruturada de filtros por escopo, separação de bookmarks, resolução de grupos e referências."""

from __future__ import annotations

import json
import re
import zipfile
from typing import Any

DATE_LITERAL_RE = re.compile(r"(?:datetime'|date')?(\d{4}-\d{2}-\d{2})(?:T\d{2}:\d{2}:\d{2})?'?")


def _decode_utf16_strict(raw: bytes) -> str:
    if len(raw) < 2 or len(raw) % 2 != 0:
        raise ValueError("Payload UTF-16 inválido (tamanho ímpar ou vazio).")
    has_bom = raw.startswith((b"\xff\xfe", b"\xfe\xff"))
    return raw.decode("utf-16" if has_bom else "utf-16-le")


def _safe_json_loads(raw_obj: Any, *, scope: str, parse_errors: list[dict[str, str]]) -> Any:
    if raw_obj is None:
        return None
    if not isinstance(raw_obj, str):
        return raw_obj
    stripped = raw_obj.strip()
    if not stripped:
        return None
    try:
        return json.loads(stripped)
    except json.JSONDecodeError as exc:
        parse_errors.append({"scope": scope, "error": f"JSON inválido: {exc}"})
        return None


def _collect_literal_dates(node: Any, out: set[str]) -> None:
    """Extrai datas SOMENTE dentro de nós estruturados de filtro (Literal / DateSpan / Between)."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in {"Literal", "DateSpan"} and isinstance(v, dict):
                val = v.get("Value") or v.get("Expression")
                if isinstance(val, str):
                    for m in DATE_LITERAL_RE.findall(val):
                        if 2000 <= int(m[:4]) <= 2099:
                            out.add(m)
                else:
                    _collect_literal_dates(v, out)
            elif k == "Between" and isinstance(v, dict):
                for bound_key in ("Lower", "Upper", "LowerBound", "UpperBound"):
                    bound_val = v.get(bound_key)
                    if isinstance(bound_val, str):
                        for m in DATE_LITERAL_RE.findall(bound_val):
                            if 2000 <= int(m[:4]) <= 2099:
                                out.add(m)
                    else:
                        _collect_literal_dates(bound_val, out)
            else:
                _collect_literal_dates(v, out)
    elif isinstance(node, list):
        for item in node:
            _collect_literal_dates(item, out)


def _extract_filter_target(flt: dict[str, Any]) -> str:
    expr = flt.get("expression") or flt.get("field") or {}
    if isinstance(expr, dict):
        for kind in ("Column", "Measure"):
            if kind in expr and isinstance(expr[kind], dict):
                ent = expr[kind].get("Expression", {}).get("SourceRef", {}).get("Entity", "")
                prop = expr[kind].get("Property", "")
                if ent or prop:
                    return f"{ent}.{prop}".strip(".")
    return str(flt.get("name") or "unknown_filter")


def _extract_filter_entries(
    raw_filters: Any,
    *,
    scope: str,
    location: str,
    parse_errors: list[dict[str, str]],
) -> list[dict[str, Any]]:
    parsed = _safe_json_loads(raw_filters, scope=f"{location}:{scope}", parse_errors=parse_errors)
    if isinstance(parsed, dict) and "filters" in parsed:
        parsed = parsed["filters"]
    if not isinstance(parsed, list):
        return []

    entries: list[dict[str, Any]] = []
    for idx, flt in enumerate(parsed):
        if not isinstance(flt, dict):
            continue
        dates: set[str] = set()
        _collect_literal_dates(flt.get("filter") or flt, dates)
        sorted_dates = sorted(dates)
        entries.append(
            {
                "scope": scope,
                "location": location,
                "name": str(flt.get("name") or f"{scope}_filter_{idx}"),
                "target": _extract_filter_target(flt),
                "dates": sorted_dates,
                "date_range": (sorted_dates[0], sorted_dates[-1]) if sorted_dates else None,
            }
        )
    return entries


def extract_structured_filter_context(zf: zipfile.ZipFile) -> dict[str, Any]:
    """Extrai filtros ativos por escopo (report/page/visual/slicer) sem regex cego nem except:pass."""
    filters_by_scope: dict[str, list[dict[str, Any]]] = {
        "report": [],
        "page": [],
        "visual": [],
        "slicer": [],
    }
    parse_errors: list[dict[str, str]] = []
    names = set(zf.namelist())

    # 1. Legacy Report/Layout (JSON UTF-16LE)
    if "Report/Layout" in names:
        try:
            txt = _decode_utf16_strict(zf.read("Report/Layout"))
            layout = json.loads(txt)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            parse_errors.append({"scope": "Report/Layout", "error": str(exc)})
            layout = None

        if isinstance(layout, dict):
            filters_by_scope["report"].extend(
                _extract_filter_entries(layout.get("filters"), scope="report", location="Report/Layout", parse_errors=parse_errors)
            )
            for sec in layout.get("sections", []):
                if not isinstance(sec, dict):
                    continue
                pname = str(sec.get("name") or sec.get("displayName") or "page")
                filters_by_scope["page"].extend(
                    _extract_filter_entries(sec.get("filters"), scope="page", location=f"page:{pname}", parse_errors=parse_errors)
                )
                for vc in sec.get("visualContainers", []):
                    if not isinstance(vc, dict):
                        continue
                    cfg = _safe_json_loads(vc.get("config"), scope=f"visual:{pname}", parse_errors=parse_errors)
                    sv = cfg.get("singleVisual", {}) if isinstance(cfg, dict) else {}
                    vname = str(cfg.get("name") or "visual") if isinstance(cfg, dict) else "visual"
                    vtype = str(sv.get("visualType") or "")
                    filters_by_scope["visual"].extend(
                        _extract_filter_entries(vc.get("filters"), scope="visual", location=f"visual:{pname}/{vname}", parse_errors=parse_errors)
                    )
                    if vtype == "slicer":
                        slicer_dates: set[str] = set()
                        _collect_literal_dates(sv.get("objects", {}), slicer_dates)
                        if slicer_dates:
                            sd = sorted(slicer_dates)
                            filters_by_scope["slicer"].append(
                                {
                                    "scope": "slicer",
                                    "location": f"slicer:{pname}/{vname}",
                                    "name": vname,
                                    "target": vname,
                                    "dates": sd,
                                    "date_range": (sd[0], sd[-1]),
                                }
                            )

    # 2. PBIR moderno (Report/definition/**/*.json)
    for name in sorted(names):
        if not (name.startswith("Report/definition/") and name.endswith(".json")):
            continue
        try:
            doc = json.loads(zf.read(name).decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            parse_errors.append({"scope": name, "error": str(exc)})
            continue
        if not isinstance(doc, dict):
            continue
        if name.endswith("/report.json"):
            filters_by_scope["report"].extend(
                _extract_filter_entries(doc.get("filterConfig"), scope="report", location=name, parse_errors=parse_errors)
            )
        elif name.endswith("/page.json"):
            filters_by_scope["page"].extend(
                _extract_filter_entries(doc.get("filterConfig"), scope="page", location=name, parse_errors=parse_errors)
            )
        elif name.endswith("/visual.json"):
            filters_by_scope["visual"].extend(
                _extract_filter_entries(doc.get("filterConfig"), scope="visual", location=name, parse_errors=parse_errors)
            )
            vis_obj = doc.get("visual") or {}
            if isinstance(vis_obj, dict) and vis_obj.get("visualType") == "slicer":
                slicer_dates = set()
                _collect_literal_dates(vis_obj.get("objects", {}), slicer_dates)
                if slicer_dates:
                    sd = sorted(slicer_dates)
                    filters_by_scope["slicer"].append(
                        {
                            "scope": "slicer",
                            "location": name,
                            "name": str(doc.get("name") or "slicer"),
                            "target": str(doc.get("name") or "slicer"),
                            "dates": sd,
                            "date_range": (sd[0], sd[-1]),
                        }
                    )

    all_entries = [e for lst in filters_by_scope.values() for e in lst]
    all_dates = sorted({d for e in all_entries for d in e.get("dates", [])})
    distinct_ranges = {e["date_range"] for e in all_entries if e.get("date_range")}
    has_conflicts = len(distinct_ranges) > 1

    date_start = all_dates[0] if len(all_dates) >= 1 else None
    date_end = all_dates[-1] if len(all_dates) >= 2 else (all_dates[0] if len(all_dates) == 1 else None)
    effective_context_proven = (not parse_errors) and (not has_conflicts)

    warning: str | None = None
    if parse_errors:
        warning = f"Falha ao interpretar {len(parse_errors)} estrutura(s) de filtro; contexto efetivo NÃO comprovado."
    elif has_conflicts:
        warning = (
            f"Conflito de janelas de data entre escopos ({sorted(distinct_ranges)}); "
            "confirme o filtro efetivo do visual antes de homologar."
        )
    elif date_start and date_end:
        warning = (
            f"Filtro de período detectado no Power BI original ({date_start} a {date_end}). "
            f"Use --date-start {date_start} --date-end {date_end} na reconciliação para evitar divergência de contexto!"
        )

    return {
        "detected_date_start": date_start,
        "detected_date_end": date_end,
        "detected_dates": all_dates[:20],
        "active_filters_count": len(all_entries),
        "filters_by_scope": filters_by_scope,
        "distinct_date_ranges": [list(r) for r in sorted(distinct_ranges)],
        "has_conflicts": has_conflicts,
        "parse_errors": parse_errors,
        "effective_context_proven": effective_context_proven,
        "homologation_warning": warning,
    }


def _extract_reference_fields_from_objects(obj: Any, out: set[str]) -> None:
    """Captura campos/medidas referenciados fora de projections (ex.: cardVisual referenceLabel, títulos dinâmicos)."""
    if isinstance(obj, dict):
        for kind in ("Measure", "Column"):
            if kind in obj and isinstance(obj[kind], dict):
                ent = obj[kind].get("Expression", {}).get("SourceRef", {}).get("Entity", "")
                prop = obj[kind].get("Property", "")
                if ent and prop:
                    out.add(f"{ent}.{prop}")
        for v in obj.values():
            _extract_reference_fields_from_objects(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _extract_reference_fields_from_objects(item, out)


def extract_bookmarks_and_layout_metadata(zf: zipfile.ZipFile) -> dict[str, Any]:
    """Extrai bookmarks separados de páginas, resolve coordenadas absolutas de grupos, isHidden e reference_fields."""
    parse_errors: list[dict[str, str]] = []
    bookmarks: list[dict[str, Any]] = []
    pages: list[dict[str, Any]] = []
    names = set(zf.namelist())

    # 1. Bookmarks PBIR (Report/definition/bookmarks/*.bookmark.json)
    for name in sorted(names):
        if name.startswith("Report/definition/bookmarks/") and name.endswith(".json"):
            if name.endswith("/bookmarks.json"):
                continue
            try:
                bm = json.loads(zf.read(name).decode("utf-8-sig"))
                if isinstance(bm, dict):
                    bookmarks.append(
                        {
                            "name": str(bm.get("name") or name),
                            "displayName": str(bm.get("displayName") or bm.get("name") or ""),
                            "source": name,
                        }
                    )
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                parse_errors.append({"scope": name, "error": str(exc)})

    # 2. Legacy Report/Layout
    if "Report/Layout" in names:
        try:
            layout = json.loads(_decode_utf16_strict(zf.read("Report/Layout")))
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            parse_errors.append({"scope": "Report/Layout", "error": str(exc)})
            layout = None

        if isinstance(layout, dict):
            root_cfg = _safe_json_loads(layout.get("config"), scope="Report/Layout:config", parse_errors=parse_errors)
            if isinstance(root_cfg, dict):
                for bm in root_cfg.get("bookmarks", []):
                    if isinstance(bm, dict):
                        bookmarks.append(
                            {
                                "name": str(bm.get("name") or ""),
                                "displayName": str(bm.get("displayName") or bm.get("name") or ""),
                                "source": "Report/Layout:config.bookmarks",
                            }
                        )

            for idx, sec in enumerate(layout.get("sections", []), 1):
                if not isinstance(sec, dict):
                    continue
                group_coords: dict[str, tuple[float, float, str | None]] = {}
                raw_visuals: list[dict[str, Any]] = []
                for vc in sec.get("visualContainers", []):
                    if not isinstance(vc, dict):
                        continue
                    cfg = _safe_json_loads(vc.get("config"), scope=f"section:{idx}", parse_errors=parse_errors)
                    if not isinstance(cfg, dict):
                        cfg = {}
                    vname = str(cfg.get("name") or f"vis_{idx}_{len(raw_visuals)}")
                    parent = cfg.get("parentGroupName")
                    x = float(vc.get("x", 0) or 0)
                    y = float(vc.get("y", 0) or 0)
                    if "singleVisualGroup" in cfg:
                        group_coords[vname] = (x, y, str(parent) if parent else None)
                        continue
                    sv = cfg.get("singleVisual") or {}
                    display_mode = (sv.get("display") or {}).get("mode") if isinstance(sv, dict) else None
                    is_hidden = bool(display_mode == "hidden" or vc.get("isHidden") is True)
                    ref_fields: set[str] = set()
                    if isinstance(sv, dict):
                        _extract_reference_fields_from_objects(sv.get("objects"), ref_fields)
                        _extract_reference_fields_from_objects(sv.get("vcObjects"), ref_fields)
                    raw_visuals.append(
                        {
                            "name": vname,
                            "visualType": str(sv.get("visualType") or "textbox") if isinstance(sv, dict) else "textbox",
                            "x": x,
                            "y": y,
                            "width": float(vc.get("width", 240) or 240),
                            "height": float(vc.get("height", 140) or 140),
                            "parent_group": str(parent) if parent else None,
                            "is_hidden": is_hidden,
                            "reference_fields": sorted(ref_fields),
                        }
                    )

                for rv in raw_visuals:
                    ax, ay = rv["x"], rv["y"]
                    seen: set[str] = set()
                    cur = rv["parent_group"]
                    while cur and cur in group_coords and cur not in seen:
                        seen.add(cur)
                        gx, gy, gparent = group_coords[cur]
                        ax += gx
                        ay += gy
                        cur = gparent
                    rv["abs_x"] = ax
                    rv["abs_y"] = ay

                pages.append(
                    {
                        "id": str(sec.get("name") or f"page_{idx:02d}"),
                        "displayName": str(sec.get("displayName") or f"Página {idx}"),
                        "groups_count": len(group_coords),
                        "visuals": raw_visuals,
                    }
                )

    return {
        "pages": pages,
        "pages_count": len(pages),
        "bookmarks": bookmarks,
        "bookmarks_count": len(bookmarks),
        "parse_errors": parse_errors,
    }
