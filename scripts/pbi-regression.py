#!/usr/bin/env python3
"""Power BI Regression, Indicator Mutation & Dashboard Recreation Engine (Python puro).

Permite manipular arquivos do Power BI (PBIP, TMDL, PBIR 2.15.0 e .pbit) sem abrir o
Power BI Desktop e executar testes completos de regressão:
- R1: Regressão estrutural e schema (PBIP + TMDL UTF-8 + PBIR 2.15.0)
- R2: Diff semântico e alteração controlada de indicadores (add / update / remove)
- R3: Regressão de layout visual (colisão de bounding boxes e estouro de canvas)
- R4: Regressão numérica de KPIs (avaliador DAX real multi-fatia vs baseline)
- R5: Testes negativos (fault injection: visual órfão, colisão de layout, drift silencioso)
- R6: Recriação completa de dashboard (PBIP/PBIR 2.15 + .pbip.zip + .pbit UTF-16LE limpo)
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent

PBIR_REPORT_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.1.0/schema.json"
PBIR_PAGES_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json"
PBIR_PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
PBIR_VISUAL_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.5.0/schema.json"
PBIR_VERSION_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json"

MEASURE_HEADER_RE = re.compile(r"^[ \t]*measure\s+(?:'([^']+)'|([^\s=]+))\s*=\s*(.*)$")

# Dataset de referência alinhado 1:1 com metric_parity.py e orders_bi_app
REFERENCE_ROWS: list[dict[str, Any]] = [
    {"order_date": "2026-01-15", "order_year": 2026, "country_code": "BR", "completed_orders": 640, "gross_revenue": 248000.0, "net_revenue": 223200.0},
    {"order_date": "2026-02-18", "order_year": 2026, "country_code": "BR", "completed_orders": 780, "gross_revenue": 292000.0, "net_revenue": 262800.0},
    {"order_date": "2026-01-20", "order_year": 2026, "country_code": "US", "completed_orders": 470, "gross_revenue": 202000.0, "net_revenue": 183820.0},
    {"order_date": "2026-02-22", "order_year": 2026, "country_code": "US", "completed_orders": 510, "gross_revenue": 218000.0, "net_revenue": 198380.0},
    {"order_date": "2026-02-10", "order_year": 2026, "country_code": "MX", "completed_orders": 510, "gross_revenue": 190000.0, "net_revenue": 169100.0},
    {"order_date": "2025-11-12", "order_year": 2025, "country_code": "BR", "completed_orders": 1180, "gross_revenue": 430000.0, "net_revenue": 382700.0},
    {"order_date": "2025-12-05", "order_year": 2025, "country_code": "US", "completed_orders": 810, "gross_revenue": 340000.0, "net_revenue": 306000.0},
]

SLICES: list[tuple[str, dict[str, Any]]] = [
    ("ALL", {}),
    ("BR", {"country_code": "BR"}),
    ("US", {"country_code": "US"}),
    ("MX", {"country_code": "MX"}),
    ("YEAR_2026", {"order_year": 2026}),
]


def _load_script(name: str):
    path = SCRIPTS_DIR / name
    spec = importlib.util.spec_from_file_location(name.replace("-", "_").replace(".py", ""), path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _parse_tmdl_measures(project_dir: Path) -> dict[str, dict[str, Any]]:
    measures: dict[str, dict[str, Any]] = {}
    sem_dirs = [p for p in project_dir.iterdir() if p.is_dir() and p.name.endswith(".SemanticModel")]
    for sem in sem_dirs:
        def_dir = sem / "definition"
        if not def_dir.exists():
            continue
        for tmdl in sorted(def_dir.rglob("*.tmdl")):
            text = tmdl.read_text(encoding="utf-8")
            m_tbl = re.search(r"^[ \t]*table\s+(?:'([^']+)'|([^\s]+))", text, re.M)
            table_name = (m_tbl.group(1) or m_tbl.group(2)) if m_tbl else tmdl.stem
            lines = text.splitlines()
            i = 0
            while i < len(lines):
                m = MEASURE_HEADER_RE.match(lines[i])
                if not m:
                    i += 1
                    continue
                name = m.group(1) or m.group(2)
                expr_parts = [m.group(3).strip()] if m.group(3).strip() else []
                fmt = ""
                folder = ""
                i += 1
                while i < len(lines):
                    ln = lines[i]
                    if re.match(r"^\t(?:measure|column|partition|hierarchy)\b", ln) or (ln and not ln[0].isspace()):
                        break
                    s = ln.strip()
                    if s.startswith("formatString:"):
                        fmt = s.split(":", 1)[1].strip().strip('"')
                    elif s.startswith("displayFolder:"):
                        folder = s.split(":", 1)[1].strip().strip('"')
                    elif s and not s.startswith(("lineageTag:", "annotation ", "///")):
                        expr_parts.append(s)
                    i += 1
                measures[name] = {
                    "name": name,
                    "table": table_name,
                    "file": tmdl.relative_to(project_dir).as_posix(),
                    "expression": " ".join(expr_parts).strip(),
                    "formatString": fmt,
                    "displayFolder": folder,
                }
    return measures


def _parse_pbir_layout(project_dir: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    pages: list[dict[str, Any]] = []
    visuals: list[dict[str, Any]] = []
    layout_issues: list[dict[str, Any]] = []

    rep_dirs = [p for p in project_dir.iterdir() if p.is_dir() and p.name.endswith(".Report")]
    for rep in rep_dirs:
        pages_dir = rep / "definition" / "pages"
        if not pages_dir.exists():
            continue
        for page_json in sorted(pages_dir.glob("*/page.json")):
            pdata = json.loads(page_json.read_text(encoding="utf-8"))
            pid = pdata.get("name") or page_json.parent.name
            pw = float(pdata.get("width", 1280))
            ph = float(pdata.get("height", 720))
            pages.append({"name": pid, "displayName": pdata.get("displayName", pid), "width": pw, "height": ph})

            page_boxes: list[dict[str, Any]] = []
            vis_dir = page_json.parent / "visuals"
            if vis_dir.exists():
                for vfile in sorted(vis_dir.glob("*/visual.json")):
                    vdata = json.loads(vfile.read_text(encoding="utf-8"))
                    vid = vdata.get("name") or vfile.parent.name
                    pos = vdata.get("position", {})
                    x = float(pos.get("x", 0))
                    y = float(pos.get("y", 0))
                    w = float(pos.get("width", 0))
                    h = float(pos.get("height", 0))
                    vtype = vdata.get("visual", {}).get("visualType", "unknown")

                    refs: list[str] = []
                    qs = vdata.get("visual", {}).get("query", {}).get("queryState", {})
                    for bucket in qs.values():
                        if isinstance(bucket, dict):
                            for proj in bucket.get("projections", []):
                                mf = proj.get("field", {}).get("Measure")
                                if isinstance(mf, dict) and mf.get("Property"):
                                    refs.append(str(mf["Property"]))

                    title = ""
                    title_list = vdata.get("visual", {}).get("visualContainerObjects", {}).get("title", [])
                    if title_list:
                        lit = title_list[0].get("properties", {}).get("text", {}).get("expr", {}).get("Literal", {}).get("Value", "")
                        title = str(lit).strip("'")

                    vrec = {
                        "id": vid,
                        "page": pid,
                        "visualType": vtype,
                        "title": title,
                        "measures": refs,
                        "position": {"x": x, "y": y, "width": w, "height": h},
                    }
                    visuals.append(vrec)
                    page_boxes.append(vrec)

                    if x < 0 or y < 0 or (x + w) > pw + 0.01 or (y + h) > ph + 0.01:
                        layout_issues.append({
                            "rule": "LAYOUT_OUT_OF_CANVAS",
                            "page": pid,
                            "visual": vid,
                            "message": f"Visual '{vid}' ({x}+{w}x{y}+{h}) ultrapassa o canvas {pw}x{ph}.",
                        })

            for idx_a in range(len(page_boxes)):
                a = page_boxes[idx_a]["position"]
                for idx_b in range(idx_a + 1, len(page_boxes)):
                    b = page_boxes[idx_b]["position"]
                    overlap_x = min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"])
                    overlap_y = min(a["y"] + a["height"], b["y"] + b["height"]) - max(a["y"], b["y"])
                    if overlap_x > 1.0 and overlap_y > 1.0:
                        layout_issues.append({
                            "rule": "LAYOUT_VISUAL_OVERLAP",
                            "page": pid,
                            "visuals": [page_boxes[idx_a]["id"], page_boxes[idx_b]["id"]],
                            "message": f"Sobreposição detectada entre '{page_boxes[idx_a]['id']}' e '{page_boxes[idx_b]['id']}' ({overlap_x:.1f}x{overlap_y:.1f}px).",
                        })

    return pages, visuals, layout_issues


def _eval_dax_measure(
    measure_name: str,
    measures: dict[str, dict[str, Any]],
    rows: list[dict[str, Any]],
    _stack: set[str] | None = None,
) -> float | None:
    stack = set(_stack or set())
    if measure_name in stack:
        raise ValueError(f"Referência circular DAX detectada: {measure_name}")
    if measure_name not in measures:
        raise KeyError(f"Medida DAX desconhecida: {measure_name}")
    stack.add(measure_name)
    expr = measures[measure_name]["expression"].strip()

    # Trata bloqueio multi-moeda: IF(HASONEVALUE(tabela[coluna]), expr_true, BLANK())
    m_if_one = re.fullmatch(
        r"IF\s*\(\s*HASONEVALUE\s*\(\s*[A-Za-z0-9_']+\[([A-Za-z0-9_]+)\]\s*\)\s*,\s*(.+?)\s*,\s*BLANK\s*\(\s*\)\s*\)",
        expr,
        re.IGNORECASE,
    )
    if m_if_one:
        col = m_if_one.group(1)
        distinct_vals = {r.get(col) for r in rows if r.get(col) is not None}
        if len(distinct_vals) > 1:
            return None
        expr = m_if_one.group(2).strip()

    # Trata TOTALYTD([Measure], dim_calendar[order_date])
    m_ytd = re.fullmatch(r"TOTALYTD\s*\(\s*\[([^\]]+)\]\s*,\s*[^)]+\)", expr, re.I)
    if m_ytd:
        ref = m_ytd.group(1)
        if not rows:
            return 0.0
        max_year = max(int(r["order_year"]) for r in rows)
        ytd_rows = [r for r in rows if int(r["order_year"]) == max_year]
        return _eval_dax_measure(ref, measures, ytd_rows, stack)

    # Substitui SUM(tabela[coluna]) pelo valor agregado real
    def _replace_sum(match: re.Match[str]) -> str:
        col = match.group(1)
        total = sum(float(r.get(col, 0.0)) for r in rows)
        return repr(total)

    py_expr = re.sub(r"\bSUM\s*\(\s*[A-Za-z0-9_']+\[([A-Za-z0-9_]+)\]\s*\)", _replace_sum, expr, flags=re.I)

    # Substitui referências de medidas [Measure Name]; propaga None (BLANK) se qualquer medida for None
    has_blank_ref = False

    def _replace_ref(match: re.Match[str]) -> str:
        nonlocal has_blank_ref
        ref_name = match.group(1)
        val = _eval_dax_measure(ref_name, measures, rows, stack)
        if val is None:
            has_blank_ref = True
            return "None"
        return repr(val)

    py_expr = re.sub(r"\[([^\]]+)\]", _replace_ref, py_expr)
    if has_blank_ref:
        return None

    # Normaliza nomes de funções DAX seguras para funções Python locais
    py_expr = re.sub(r"\bCOALESCE\s*\(", "_coalesce(", py_expr, flags=re.I)
    py_expr = re.sub(r"\bDIVIDE\s*\(", "_divide(", py_expr, flags=re.I)
    py_expr = re.sub(r"\bABS\s*\(", "abs(", py_expr, flags=re.I)
    py_expr = re.sub(r"\bROUND\s*\(", "round(", py_expr, flags=re.I)

    def _coalesce(*vals: Any) -> float:
        for v in vals:
            if v is not None:
                return float(v)
        return 0.0

    def _divide(num: float, den: float, alt: float = 0.0) -> float:
        return float(num) / float(den) if float(den) != 0.0 else float(alt)

    def _round(val: float, digits: float = 0) -> float:
        return round(float(val), int(digits))

    allowed_funcs = {"_coalesce": _coalesce, "_divide": _divide, "abs": abs, "round": _round}
    tree = ast.parse(py_expr, mode="eval")

    def _eval_node(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval_node(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            v = _eval_node(node.operand)
            return v if isinstance(node.op, ast.UAdd) else -v
        if isinstance(node, ast.BinOp):
            left = _eval_node(node.left)
            right = _eval_node(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right if right != 0.0 else 0.0
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in allowed_funcs:
            args = [_eval_node(a) for a in node.args]
            return float(allowed_funcs[node.func.id](*args))
        raise ValueError(f"Expressão DAX não suportada pelo avaliador seguro: {expr}")

    return round(_eval_node(tree), 6)


def capture_snapshot(project_dir: Path) -> dict[str, Any]:
    gate_mod = _load_script("pbi-tmdl-gate.py")
    gate_res = gate_mod.validate_pbip(project_dir, strict=True)
    measures = _parse_tmdl_measures(project_dir)
    pages, visuals, layout_issues = _parse_pbir_layout(project_dir)

    kpis: dict[str, dict[str, float]] = {}
    eval_errors: list[str] = []
    for slice_name, flt in SLICES:
        srows = [r for r in REFERENCE_ROWS if all(r.get(k) == v for k, v in flt.items())]
        kpis[slice_name] = {}
        for mname in sorted(measures):
            try:
                kpis[slice_name][mname] = _eval_dax_measure(mname, measures, srows)
            except Exception as exc:  # noqa: BLE001
                eval_errors.append(f"{slice_name}::{mname}: {exc}")

    return {
        "ok": gate_res["ok"] and len(layout_issues) == 0 and len(eval_errors) == 0,
        "project_dir": str(project_dir),
        "gate": gate_res,
        "measures": measures,
        "pages": pages,
        "visuals": visuals,
        "layout_issues": layout_issues,
        "kpis": kpis,
        "eval_errors": eval_errors,
    }


def update_measure_in_pbip(
    project_dir: Path,
    measure_name: str,
    new_expression: str,
    new_format_string: str | None = None,
    new_visual_title: str | None = None,
) -> dict[str, Any]:
    sem_dirs = [p for p in project_dir.iterdir() if p.is_dir() and p.name.endswith(".SemanticModel")]
    if not sem_dirs:
        raise FileNotFoundError("Pasta *.SemanticModel não encontrada.")

    updated_file = None
    for tmdl in sorted((sem_dirs[0] / "definition").rglob("*.tmdl")):
        lines = tmdl.read_text(encoding="utf-8").splitlines()
        out_lines: list[str] = []
        i = 0
        found = False
        while i < len(lines):
            m = MEASURE_HEADER_RE.match(lines[i])
            if m and (m.group(1) or m.group(2)) == measure_name:
                found = True
                quoted = f"'{measure_name}'" if (" " in measure_name or "%" in measure_name) else measure_name
                out_lines.append(f"\tmeasure {quoted} = {new_expression.strip()}")
                i += 1
                fmt_written = False
                while i < len(lines):
                    ln = lines[i]
                    if re.match(r"^\t(?:measure|column|partition|hierarchy)\b", ln) or (ln and not ln[0].isspace()):
                        break
                    s = ln.strip()
                    if s.startswith("formatString:"):
                        if new_format_string is not None:
                            out_lines.append(f'\t\tformatString: "{new_format_string}"')
                        else:
                            out_lines.append(ln)
                        fmt_written = True
                    elif s.startswith(("displayFolder:", "lineageTag:", "annotation ", "///")) or s == "":
                        out_lines.append(ln)
                    # linhas antigas de continuação DAX são substituídas pela nova expressão
                    i += 1
                if new_format_string is not None and not fmt_written:
                    out_lines.append(f'\t\tformatString: "{new_format_string}"')
                continue
            out_lines.append(lines[i])
            i += 1

        if found:
            tmdl.write_text("\n".join(out_lines).rstrip() + "\n", encoding="utf-8")
            updated_file = tmdl.relative_to(project_dir).as_posix()
            break

    if not updated_file:
        raise ValueError(f"Medida '{measure_name}' não encontrada nos arquivos TMDL.")

    visuals_updated: list[str] = []
    if new_visual_title:
        rep_dirs = [p for p in project_dir.iterdir() if p.is_dir() and p.name.endswith(".Report")]
        for rep in rep_dirs:
            for vfile in sorted((rep / "definition" / "pages").glob("*/visuals/*/visual.json")):
                vdata = json.loads(vfile.read_text(encoding="utf-8"))
                qs = vdata.get("visual", {}).get("query", {}).get("queryState", {})
                refs = [
                    proj.get("field", {}).get("Measure", {}).get("Property")
                    for bucket in qs.values()
                    if isinstance(bucket, dict)
                    for proj in bucket.get("projections", [])
                ]
                if measure_name in refs:
                    vco = vdata.setdefault("visual", {}).setdefault("visualContainerObjects", {})
                    vco["title"] = [
                        {
                            "properties": {
                                "show": {"expr": {"Literal": {"Value": "true"}}},
                                "text": {"expr": {"Literal": {"Value": f"'{new_visual_title}'"}}},
                            }
                        }
                    ]
                    vfile.write_text(json.dumps(vdata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                    visuals_updated.append(vfile.relative_to(project_dir).as_posix())

    gate_mod = _load_script("pbi-tmdl-gate.py")
    gate = gate_mod.validate_pbip(project_dir, strict=True)
    return {
        "ok": gate["ok"],
        "measure_updated": measure_name,
        "tmdl_file": updated_file,
        "visuals_updated": visuals_updated,
        "gate": gate,
    }


def compare_snapshots(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    expected_changed: set[str] | None = None,
    allow_breaking: bool = False,
    tolerance_pct: float = 0.01,
) -> dict[str, Any]:
    expected = expected_changed or set()
    base_m = baseline["measures"]
    cand_m = candidate["measures"]

    added_measures = sorted(set(cand_m) - set(base_m))
    removed_measures = sorted(set(base_m) - set(cand_m))
    modified_measures = sorted(
        m for m in (set(base_m) & set(cand_m))
        if base_m[m]["expression"] != cand_m[m]["expression"] or base_m[m]["formatString"] != cand_m[m]["formatString"]
    )

    base_v = {v["id"]: v for v in baseline["visuals"]}
    cand_v = {v["id"]: v for v in candidate["visuals"]}
    added_visuals = sorted(set(cand_v) - set(base_v))
    removed_visuals = sorted(set(base_v) - set(cand_v))
    modified_visuals = sorted(v for v in (set(base_v) & set(cand_v)) if base_v[v] != cand_v[v])

    regressions: list[dict[str, Any]] = []

    if not candidate["gate"]["ok"]:
        regressions.append({
            "layer": "R1_STRUCTURAL",
            "message": f"pbi-tmdl-gate falhou com {candidate['gate']['blocking_errors']} erro(s) bloqueante(s).",
            "findings": candidate["gate"]["findings"],
        })

    if candidate["layout_issues"]:
        regressions.append({
            "layer": "R3_LAYOUT",
            "message": f"{len(candidate['layout_issues'])} problema(s) de layout visual detectado(s).",
            "issues": candidate["layout_issues"],
        })

    if removed_measures and not allow_breaking:
        regressions.append({
            "layer": "R2_BREAKING_REMOVAL",
            "message": f"Medidas removidas sem aprovação (--allow-breaking): {removed_measures}",
        })

    if candidate["eval_errors"]:
        regressions.append({
            "layer": "R4_EVAL_ERROR",
            "message": f"Erro ao avaliar expressões DAX: {candidate['eval_errors']}",
        })

    numeric_diffs: list[dict[str, Any]] = []
    for slice_name, base_vals in baseline["kpis"].items():
        cand_vals = candidate["kpis"].get(slice_name, {})
        for mname, bval in base_vals.items():
            if mname not in cand_vals:
                continue
            cval = cand_vals[mname]
            if bval is None and cval is None:
                continue
            if bval is None or cval is None:
                diff_pct = 100.0
            else:
                denom = max(abs(bval), 1e-9)
                diff_pct = round(abs(cval - bval) / denom * 100.0, 4) if abs(cval - bval) > 1e-9 else 0.0
            is_expected = mname in expected
            if diff_pct > tolerance_pct:
                entry = {
                    "slice": slice_name,
                    "measure": mname,
                    "baseline": bval,
                    "candidate": cval,
                    "diff_pct": diff_pct,
                    "expected_change": is_expected,
                }
                numeric_diffs.append(entry)
                if not is_expected:
                    regressions.append({
                        "layer": "R4_NUMERICAL_DRIFT",
                        "message": f"Drift numérico não autorizado em '{mname}' [{slice_name}]: {bval} -> {cval} ({diff_pct}%).",
                    })

    return {
        "ok": len(regressions) == 0,
        "summary": {
            "added_measures": added_measures,
            "modified_measures": modified_measures,
            "removed_measures": removed_measures,
            "added_visuals": added_visuals,
            "modified_visuals": modified_visuals,
            "removed_visuals": removed_visuals,
            "layout_issues_count": len(candidate["layout_issues"]),
            "numeric_diffs_count": len(numeric_diffs),
            "regressions_count": len(regressions),
        },
        "numeric_diffs": numeric_diffs,
        "regressions": regressions,
    }


def _build_pbit_from_pbip(pbip_dir: Path, out_pbit: Path) -> dict[str, Any]:
    """Empacota um PBIP/TMDL/PBIR em um arquivo .pbit válido (UTF-16LE DataModelSchema, sem SecurityBindings)."""
    measures = _parse_tmdl_measures(pbip_dir)
    pages, visuals, _ = _parse_pbir_layout(pbip_dir)

    tables_map: dict[str, dict[str, Any]] = {}
    for m in measures.values():
        t = tables_map.setdefault(
            m["table"],
            {
                "name": m["table"],
                "columns": [
                    {"name": "order_date", "dataType": "dateTime", "sourceColumn": "order_date"},
                    {"name": "country_code", "dataType": "string", "sourceColumn": "country_code"},
                    {"name": "completed_orders", "dataType": "int64", "sourceColumn": "completed_orders"},
                    {"name": "gross_revenue", "dataType": "double", "sourceColumn": "gross_revenue"},
                    {"name": "net_revenue", "dataType": "double", "sourceColumn": "net_revenue"},
                ],
                "measures": [],
                "partitions": [{"name": m["table"], "mode": "directQuery", "source": {"type": "m", "expression": ["let Source = Databricks.Catalogs(\"workspace\", \"http_path\") in Source"]}}],
            },
        )
        t["measures"].append({
            "name": m["name"],
            "expression": m["expression"],
            "formatString": m["formatString"],
            "displayFolder": m["displayFolder"],
        })

    data_model_schema = {
        "name": pbip_dir.name,
        "compatibilityLevel": 1606,
        "model": {
            "culture": "pt-BR",
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "tables": list(tables_map.values()),
            "relationships": [],
        },
    }

    sections = []
    for idx, p in enumerate(pages):
        p_vis = [v for v in visuals if v["page"] == p["name"]]
        containers = []
        for v in p_vis:
            cfg = {
                "name": v["id"],
                "layouts": [{"id": 0, "position": v["position"]}],
                "singleVisual": {"visualType": v["visualType"], "projections": {"Values": [{"queryRef": f"gold_orders_daily.{m}"} for m in v["measures"]]}},
            }
            containers.append({
                "x": v["position"]["x"],
                "y": v["position"]["y"],
                "z": idx * 1000,
                "width": v["position"]["width"],
                "height": v["position"]["height"],
                "config": json.dumps(cfg, ensure_ascii=False),
            })
        sections.append({
            "id": idx,
            "name": p["name"],
            "displayName": p["displayName"],
            "width": p["width"],
            "height": p["height"],
            "visualContainers": containers,
        })

    report_layout = {"id": 0, "sections": sections, "config": json.dumps({"version": "5.59", "themeCollection": {"baseTheme": {"name": "CY24SU10"}}})}

    content_types = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="json" ContentType="application/json" />'
        '<Override PartName="/Version" ContentType="" />'
        '<Override PartName="/DataModelSchema" ContentType="" />'
        '<Override PartName="/Report/Layout" ContentType="" />'
        '<Override PartName="/Metadata" ContentType="" />'
        '<Override PartName="/Settings" ContentType="" />'
        '</Types>'
    )

    out_pbit.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_pbit, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        zout.writestr("[Content_Types].xml", content_types.encode("utf-8"))
        zout.writestr("Version", "1.28".encode("utf-16-le"))
        zout.writestr("DataModelSchema", json.dumps(data_model_schema, ensure_ascii=False).encode("utf-16-le"))
        zout.writestr("Report/Layout", json.dumps(report_layout, ensure_ascii=False).encode("utf-16-le"))
        zout.writestr("Metadata", json.dumps({"Version": 5, "AutoCreatedRelationships": []}).encode("utf-16-le"))
        zout.writestr("Settings", json.dumps({"Version": 4, "ReportSettings": {}}).encode("utf-16-le"))

    return {
        "ok": True,
        "pbit_path": str(out_pbit),
        "tables_count": len(tables_map),
        "measures_count": len(measures),
        "visuals_count": len(visuals),
        "security_bindings_absent": True,
    }


def _make_measure_proj(entity: str, prop: str) -> dict[str, Any]:
    return {
        "field": {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }


def _make_column_proj(entity: str, prop: str) -> dict[str, Any]:
    return {
        "field": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }


def _make_title_vco(title: str, tooltip_page: str | None = None) -> dict[str, Any]:
    vco: dict[str, Any] = {
        "title": [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
                }
            }
        ]
    }
    if tooltip_page:
        vco["visualTooltip"] = [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "type": {"expr": {"Literal": {"Value": "'ReportPage'"}}},
                    "section": {"expr": {"Literal": {"Value": f"'{tooltip_page}'"}}},
                }
            }
        ]
    return vco


def _add_toolkit_charts_and_tooltip(pbip_root: Path, rep_dir: Path, available_measures: set[str]) -> dict[str, Any]:
    """Adiciona Slicers (Toolkit), 4 gráficos PBIR 2.15 e Página de Tooltip customizada sem sobreposição."""
    pages_dir = rep_dir / "definition" / "pages"
    overview_dir = pages_dir / "overview"
    vis_dir = overview_dir / "visuals"
    page_json_path = overview_dir / "page.json"
    pdata = json.loads(page_json_path.read_text(encoding="utf-8"))

    max_y = 200.0
    max_z = 6000
    for vf in vis_dir.glob("*/visual.json"):
        vd = json.loads(vf.read_text(encoding="utf-8"))
        pos = vd.get("position", {})
        max_y = max(max_y, float(pos.get("y", 0)) + float(pos.get("height", 0)))
        max_z = max(max_z, int(pos.get("z", 6000)))

    y_toolkit = int(max_y + 28)
    y_charts = y_toolkit + 100
    y_bottom = y_charts + 344
    tooltip_page_id = "kpi_tooltip"

    # Cria página oficial de Tooltip PBIR 2.15 (320x240)
    tt_dir = pages_dir / tooltip_page_id
    tt_vis_dir = tt_dir / "visuals" / "tt01kpitooltip00001"
    tt_vis_dir.mkdir(parents=True, exist_ok=True)
    (tt_dir / "page.json").write_text(
        json.dumps(
            {
                "$schema": PBIR_PAGE_SCHEMA,
                "name": tooltip_page_id,
                "displayName": "Tooltip Executivo de KPIs",
                "displayOption": "ActualSize",
                "height": 240,
                "width": 320,
                "type": "Tooltip",
                "visibility": "HiddenInViewMode",
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    tt_measures = [m for m in ("Net Revenue", "Net Margin %", "Discount Amount", "Discount Rate %") if m in available_measures]
    (tt_vis_dir / "visual.json").write_text(
        json.dumps(
            {
                "$schema": PBIR_VISUAL_SCHEMA,
                "name": "tt01kpitooltip00001",
                "position": {"x": 12, "y": 12, "z": 1000, "width": 296, "height": 216, "tabOrder": 1000},
                "visual": {
                    "visualType": "multiRowCard",
                    "query": {"queryState": {"Values": {"projections": [_make_measure_proj("gold_orders_daily", m) for m in tt_measures]}}},
                    "visualContainerObjects": _make_title_vco("Detalhes do Indicador (Tooltip)"),
                },
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    pages_meta_path = pages_dir / "pages.json"
    pages_meta = json.loads(pages_meta_path.read_text(encoding="utf-8"))
    order = pages_meta.get("pageOrder", ["overview"])
    if tooltip_page_id not in order:
        order.append(tooltip_page_id)
    pages_meta["pageOrder"] = order
    pages_meta_path.write_text(json.dumps(pages_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    col_measures = [m for m in ("Gross Revenue", "Net Revenue", "Discount Amount") if m in available_measures]
    tbl_measures = [m for m in ("Net Revenue", "Completed Orders", "Average Ticket", "Net Margin %", "Discount Rate %") if m in available_measures]
    line_measures = [m for m in ("Net Revenue", "Net Revenue YTD") if m in available_measures]

    new_visuals = [
        {
            "name": "slc01country0000001",
            "position": {"x": 32, "y": y_toolkit, "z": max_z + 1000, "width": 590, "height": 76, "tabOrder": max_z + 1000},
            "visual": {
                "visualType": "slicer",
                "query": {"queryState": {"Values": {"projections": [_make_column_proj("gold_orders_daily", "country_code")]}}},
                "visualContainerObjects": _make_title_vco("Toolkit Filtro: País (BR / US / MX)"),
            },
        },
        {
            "name": "slc02year0000000002",
            "position": {"x": 646, "y": y_toolkit, "z": max_z + 2000, "width": 600, "height": 76, "tabOrder": max_z + 2000},
            "visual": {
                "visualType": "slicer",
                "query": {"queryState": {"Values": {"projections": [_make_column_proj("dim_calendar", "order_year")]}}},
                "visualContainerObjects": _make_title_vco("Toolkit Filtro: Ano Fiscal (2025–2026)"),
            },
        },
        {
            "name": "cht07netrevtrend0007",
            "position": {"x": 32, "y": y_charts, "z": max_z + 3000, "width": 590, "height": 320, "tabOrder": max_z + 3000},
            "visual": {
                "visualType": "lineChart",
                "query": {
                    "queryState": {
                        "Category": {"projections": [_make_column_proj("dim_calendar", "order_date")]},
                        "Y": {"projections": [_make_measure_proj("gold_orders_daily", m) for m in line_measures]},
                    }
                },
                "visualContainerObjects": _make_title_vco("Tendência Temporal: Net Revenue vs YTD", tooltip_page_id),
            },
        },
        {
            "name": "cht08grossnetdisc008",
            "position": {"x": 646, "y": y_charts, "z": max_z + 4000, "width": 600, "height": 320, "tabOrder": max_z + 4000},
            "visual": {
                "visualType": "clusteredColumnChart",
                "query": {
                    "queryState": {
                        "Category": {"projections": [_make_column_proj("gold_orders_daily", "country_code")]},
                        "Y": {"projections": [_make_measure_proj("gold_orders_daily", m) for m in col_measures]},
                    }
                },
                "visualContainerObjects": _make_title_vco("Comparativo: Gross vs Net vs Desconto por País", tooltip_page_id),
            },
        },
        {
            "name": "cht09ordersshare0009",
            "position": {"x": 32, "y": y_bottom, "z": max_z + 5000, "width": 590, "height": 280, "tabOrder": max_z + 5000},
            "visual": {
                "visualType": "donutChart",
                "query": {
                    "queryState": {
                        "Category": {"projections": [_make_column_proj("gold_orders_daily", "country_code")]},
                        "Y": {"projections": [_make_measure_proj("gold_orders_daily", "Completed Orders")]},
                    }
                },
                "visualContainerObjects": _make_title_vco("Participação de Pedidos por País", tooltip_page_id),
            },
        },
        {
            "name": "tbl10kpisummary00010",
            "position": {"x": 646, "y": y_bottom, "z": max_z + 6000, "width": 600, "height": 280, "tabOrder": max_z + 6000},
            "visual": {
                "visualType": "tableEx",
                "query": {
                    "queryState": {
                        "Values": {
                            "projections": [_make_column_proj("gold_orders_daily", "country_code")]
                            + [_make_measure_proj("gold_orders_daily", m) for m in tbl_measures]
                        }
                    }
                },
                "visualContainerObjects": _make_title_vco("Resumo Executivo Governado (Tooltip Ativo)", tooltip_page_id),
            },
        },
    ]

    for nv in new_visuals:
        out_v = vis_dir / nv["name"] / "visual.json"
        out_v.parent.mkdir(parents=True, exist_ok=True)
        payload = {"$schema": PBIR_VISUAL_SCHEMA, **nv}
        out_v.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    needed_h = int(y_bottom + 280 + 36)
    if needed_h > int(pdata.get("height", 720)):
        pdata["height"] = needed_h
        page_json_path.write_text(json.dumps(pdata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return {
        "tooltip_page": tooltip_page_id,
        "slicers_added": 2,
        "charts_added": 4,
        "page_height_expanded_to": pdata["height"],
    }


def recreate_dashboard(
    source_dir: Path,
    out_dir: Path,
    project_name: str = "OrdersExecutiveRebuilt",
    alter_measure: tuple[str, str, str | None, str | None] | None = None,
    add_kpis: list[tuple[str, str, str]] | None = None,
    include_charts_and_toolkit: bool = True,
) -> dict[str, Any]:
    """Recria completamente um projeto Power BI (PBIP/TMDL + PBIR 2.15 + .pbip.zip + .pbit) a partir de um modelo base."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    pbip_root = out_dir / project_name
    pbip_root.mkdir(parents=True, exist_ok=True)
    sem_dir = pbip_root / f"{project_name}.SemanticModel"
    rep_dir = pbip_root / f"{project_name}.Report"

    # Copia definição semântica e reconstrói estrutura PBIP/PBIR limpa com novo nome
    src_sem = next(p for p in source_dir.iterdir() if p.is_dir() and p.name.endswith(".SemanticModel"))
    src_rep = next(p for p in source_dir.iterdir() if p.is_dir() and p.name.endswith(".Report"))
    shutil.copytree(src_sem, sem_dir)
    shutil.copytree(src_rep, rep_dir)

    (pbip_root / f"{project_name}.pbip").write_text(
        json.dumps(
            {"version": "1.0", "artifacts": [{"report": {"path": f"{project_name}.Report"}}], "settings": {"enableAutoRecovery": True}},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (rep_dir / "definition.pbir").write_text(
        json.dumps({"version": "4.0", "datasetReference": {"byPath": {"path": f"../{project_name}.SemanticModel"}}}, indent=2) + "\n",
        encoding="utf-8",
    )

    # Atualiza título da página para indicar recriação governada via código
    page_json = rep_dir / "definition" / "pages" / "overview" / "page.json"
    pdata = json.loads(page_json.read_text(encoding="utf-8"))
    pdata["displayName"] = f"{project_name} (Recriado via Código — PBIR 2.15)"
    page_json.write_text(json.dumps(pdata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Aplica alteração de indicador existente se solicitado
    altered_res = None
    if alter_measure:
        m_name, m_expr, m_fmt, m_title = alter_measure
        altered_res = update_measure_in_pbip(pbip_root, m_name, m_expr, m_fmt, m_title)

    # Adiciona novos KPIs (TMDL + cardVisual PBIR 2.15 em posições livres sem colisão)
    add_mod = _load_script("pbi-add-measure.py")
    added_results = []
    for k_name, k_expr, k_fmt in (add_kpis or []):
        added_results.append(
            add_mod.add_measure_and_card(
                project_dir=pbip_root,
                table_file="gold_orders_daily.tmdl",
                measure_name=k_name,
                dax_expression=k_expr,
                format_string=k_fmt,
                display_folder="05. Indicadores Recriados",
                add_card_page="overview",
                card_title=k_name,
            )
        )

    # Adiciona Toolkit (Slicers + Tooltip Page) e 4 novos gráficos PBIR 2.15 sem colisão
    toolkit_res = None
    if include_charts_and_toolkit:
        avail = set(_parse_tmdl_measures(pbip_root).keys())
        toolkit_res = _add_toolkit_charts_and_tooltip(pbip_root, rep_dir, avail)

    # Valida PBIP recriado + layout + empacota .pbip.zip e .pbit + roundtrip pbit-to-pbip
    rebuilt_snap = capture_snapshot(pbip_root)
    studio = _load_script("pbi-pbit-studio.py")
    pbip_zip = out_dir / f"{project_name}.pbip.zip"
    pkg_res = studio.package_pbip_zip(pbip_root, pbip_zip)

    pbit_path = out_dir / f"{project_name}.pbit"
    pbit_res = _build_pbit_from_pbip(pbip_root, pbit_path)
    inspect_res = studio.inspect_pbit(pbit_path, anonymize=True)
    roundtrip_dir = out_dir / f"{project_name}_from_pbit"
    conv_res = studio.convert_pbit_to_pbip(pbit_path, roundtrip_dir, project_name=f"{project_name}RT")

    return {
        "ok": rebuilt_snap["ok"] and pkg_res["ok"] and pbit_res["ok"] and inspect_res["ok"] and conv_res["ok"],
        "pbip_dir": str(pbip_root),
        "pbip_zip": str(pbip_zip),
        "pbit_file": str(pbit_path),
        "altered": altered_res["measure_updated"] if altered_res else None,
        "added_kpis": [r["measure_added"] for r in added_results],
        "toolkit_and_charts": toolkit_res,
        "pages_count": len(rebuilt_snap["pages"]),
        "measures_count": len(rebuilt_snap["measures"]),
        "visuals_count": len(rebuilt_snap["visuals"]),
        "layout_issues_count": len(rebuilt_snap["layout_issues"]),
        "pbit_roundtrip_tables": conv_res["tables_exported_tmdl"],
        "pbit_inspect_measures": inspect_res["counts"]["measures"],
    }


def run_full_regression_suite(project_dir: Path) -> dict[str, Any]:
    """Executa todas as 6 camadas de regressão (R1–R6) em diretório temporário isolado."""
    baseline = capture_snapshot(project_dir)
    results: dict[str, Any] = {}

    # R1: Baseline estrutural e layout
    results["R1_baseline_structural_and_layout"] = {
        "passed": baseline["ok"] and baseline["gate"]["blocking_errors"] == 0 and len(baseline["layout_issues"]) == 0,
        "measures": len(baseline["measures"]),
        "visuals": len(baseline["visuals"]),
        "layout_issues": len(baseline["layout_issues"]),
    }

    with tempfile.TemporaryDirectory(prefix="pbi-regression-") as tmp:
        tmp_path = Path(tmp)

        # R2: Alteração controlada de indicador + adição de 2 novos KPIs + verificação de 0% drift nos intocados
        cand_dir = tmp_path / "candidate_ok"
        shutil.copytree(project_dir, cand_dir)
        update_measure_in_pbip(
            cand_dir,
            measure_name="Net Margin %",
            new_expression="DIVIDE([Net Revenue], [Gross Revenue], 0) * 100",
            new_format_string="0.00",
            new_visual_title="Margem Líquida (pts %)",
        )
        add_mod = _load_script("pbi-add-measure.py")
        add_mod.add_measure_and_card(
            project_dir=cand_dir,
            table_file="gold_orders_daily.tmdl",
            measure_name="Discount Amount",
            dax_expression="[Gross Revenue] - [Net Revenue]",
            format_string="#,##0.00",
            display_folder="05. Regressão",
            add_card_page="overview",
            card_title="Desconto Total",
        )
        add_mod.add_measure_and_card(
            project_dir=cand_dir,
            table_file="gold_orders_daily.tmdl",
            measure_name="Discount Rate %",
            dax_expression="DIVIDE([Discount Amount], [Gross Revenue], 0)",
            format_string="0.0%",
            display_folder="05. Regressão",
            add_card_page="overview",
            card_title="Taxa de Desconto %",
        )
        cand_snap = capture_snapshot(cand_dir)
        diff_ok = compare_snapshots(baseline, cand_snap, expected_changed={"Net Margin %"})
        results["R2_controlled_mutation_and_zero_drift"] = {
            "passed": diff_ok["ok"]
            and "Discount Amount" in diff_ok["summary"]["added_measures"]
            and "Discount Rate %" in diff_ok["summary"]["added_measures"]
            and "Net Margin %" in diff_ok["summary"]["modified_measures"]
            and cand_snap["kpis"]["ALL"]["Discount Amount"] is None
            and cand_snap["kpis"]["BR"]["Discount Amount"] == 101300.0,
            "summary": diff_ok["summary"],
            "new_kpi_all_discount_amount": cand_snap["kpis"]["ALL"].get("Discount Amount"),
            "new_kpi_br_discount_amount": cand_snap["kpis"]["BR"].get("Discount Amount"),
            "new_kpi_all_discount_rate": cand_snap["kpis"]["ALL"].get("Discount Rate %"),
        }

        # R3 (Fault Injection 1): Remoção de medida referenciada por visual + antipadrão DAX `/`
        fault1_dir = tmp_path / "fault_breaking"
        shutil.copytree(project_dir, fault1_dir)
        tmdl_f1 = fault1_dir / "OrdersExecutive.SemanticModel" / "definition" / "tables" / "gold_orders_daily.tmdl"
        txt_f1 = tmdl_f1.read_text(encoding="utf-8")
        txt_f1 = re.sub(r"\tmeasure 'Average Ticket' = [^\n]+\n", "\tmeasure 'Average Ticket' = [Net Revenue] / [Completed Orders]\n", txt_f1)
        txt_f1 = re.sub(r"\tmeasure 'Completed Orders' = [^\n]+\n\t\tformatString:[^\n]+\n\t\tdisplayFolder:[^\n]+\n", "", txt_f1)
        tmdl_f1.write_text(txt_f1, encoding="utf-8")
        diff_f1 = compare_snapshots(baseline, capture_snapshot(fault1_dir))
        layers_f1 = {r["layer"] for r in diff_f1["regressions"]}
        results["R3_negative_breaking_and_dax_antipattern"] = {
            "passed": (diff_f1["ok"] is False) and ("R1_STRUCTURAL" in layers_f1) and ("R2_BREAKING_REMOVAL" in layers_f1),
            "blocked_correctly": not diff_f1["ok"],
            "triggered_layers": sorted(layers_f1),
        }

        # R4 (Fault Injection 2): Colisão de layout visual + estouro de canvas
        fault2_dir = tmp_path / "fault_layout"
        shutil.copytree(project_dir, fault2_dir)
        v_f2 = fault2_dir / "OrdersExecutive.Report" / "definition" / "pages" / "overview" / "visuals" / "kpi02orders000000002" / "visual.json"
        vd = json.loads(v_f2.read_text(encoding="utf-8"))
        vd["position"]["x"] = 40  # colide com kpi01netrevenue00001
        vd["position"]["width"] = 1400  # estoura canvas 1280
        v_f2.write_text(json.dumps(vd, indent=2) + "\n", encoding="utf-8")
        diff_f2 = compare_snapshots(baseline, capture_snapshot(fault2_dir))
        layers_f2 = {r["layer"] for r in diff_f2["regressions"]}
        results["R4_negative_layout_collision_and_overflow"] = {
            "passed": (diff_f2["ok"] is False) and ("R3_LAYOUT" in layers_f2),
            "blocked_correctly": not diff_f2["ok"],
            "triggered_layers": sorted(layers_f2),
        }

        # R5 (Fault Injection 3): Drift numérico silencioso em Net Revenue (-5%) sem aprovação
        fault3_dir = tmp_path / "fault_drift"
        shutil.copytree(project_dir, fault3_dir)
        update_measure_in_pbip(
            fault3_dir,
            measure_name="Net Revenue",
            new_expression="COALESCE(SUM(gold_orders_daily[net_revenue]), 0) * 0.95",
        )
        diff_f3 = compare_snapshots(baseline, capture_snapshot(fault3_dir))
        layers_f3 = {r["layer"] for r in diff_f3["regressions"]}
        results["R5_negative_silent_numerical_drift"] = {
            "passed": (diff_f3["ok"] is False) and ("R4_NUMERICAL_DRIFT" in layers_f3),
            "blocked_correctly": not diff_f3["ok"],
            "triggered_layers": sorted(layers_f3),
            "detected_diffs": len(diff_f3["numeric_diffs"]),
        }

        # R6: Recriação completa do Dashboard (PBIP/PBIR 2.15 + .pbip.zip + .pbit UTF-16LE + roundtrip)
        recreate_out = tmp_path / "rebuilt_workspace"
        r6 = recreate_dashboard(
            source_dir=project_dir,
            out_dir=recreate_out,
            project_name="OrdersExecutiveV2",
            alter_measure=("Net Margin %", "DIVIDE([Net Revenue], [Gross Revenue], 0)", "0.00%", "Margem Líquida V2"),
            add_kpis=[
                ("Discount Amount", "[Gross Revenue] - [Net Revenue]", "R$ #,##0.00"),
                ("Discount Rate %", "DIVIDE([Discount Amount], [Gross Revenue], 0)", "0.0%"),
            ],
        )
        results["R6_full_dashboard_recreation_and_pbit_roundtrip"] = {
            "passed": r6["ok"] and r6["measures_count"] == 8 and r6["visuals_count"] == 15 and r6["pages_count"] == 2 and r6["layout_issues_count"] == 0,
            "pages_count": r6["pages_count"],
            "measures_count": r6["measures_count"],
            "visuals_count": r6["visuals_count"],
            "toolkit_and_charts": r6["toolkit_and_charts"],
            "pbit_inspect_measures": r6["pbit_inspect_measures"],
            "pbit_roundtrip_tables": r6["pbit_roundtrip_tables"],
        }

    all_passed = all(v["passed"] for v in results.values())
    return {
        "ok": all_passed,
        "suite": "powerbi-regression-and-recreation",
        "layers_passed": sum(1 for v in results.values() if v["passed"]),
        "layers_total": len(results),
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Power BI Regression, Mutation & Dashboard Recreation Engine")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_snap = sub.add_parser("snapshot")
    p_snap.add_argument("--project-dir", default="bi/orders_executive")

    p_upd = sub.add_parser("update-measure")
    p_upd.add_argument("--project-dir", default="bi/orders_executive")
    p_upd.add_argument("--name", required=True)
    p_upd.add_argument("--expression", required=True)
    p_upd.add_argument("--format-string", default=None)
    p_upd.add_argument("--visual-title", default=None)

    p_diff = sub.add_parser("diff")
    p_diff.add_argument("--baseline-dir", required=True)
    p_diff.add_argument("--candidate-dir", required=True)
    p_diff.add_argument("--expected-changed", default="")
    p_diff.add_argument("--allow-breaking", action="store_true")

    p_rec = sub.add_parser("recreate-dash")
    p_rec.add_argument("--source-dir", default="bi/orders_executive")
    p_rec.add_argument("--out-dir", required=True)
    p_rec.add_argument("--project-name", default="OrdersExecutiveV2")

    p_suite = sub.add_parser("run-suite")
    p_suite.add_argument("--project-dir", default="bi/orders_executive")

    args = parser.parse_args()
    if args.cmd == "snapshot":
        out = capture_snapshot(Path(args.project_dir).resolve())
    elif args.cmd == "update-measure":
        out = update_measure_in_pbip(
            Path(args.project_dir).resolve(),
            args.name,
            args.expression,
            args.format_string,
            args.visual_title,
        )
    elif args.cmd == "diff":
        exp = {x.strip() for x in args.expected_changed.split(",") if x.strip()}
        out = compare_snapshots(
            capture_snapshot(Path(args.baseline_dir).resolve()),
            capture_snapshot(Path(args.candidate_dir).resolve()),
            expected_changed=exp,
            allow_breaking=args.allow_breaking,
        )
    elif args.cmd == "recreate-dash":
        out = recreate_dashboard(
            Path(args.source_dir).resolve(),
            Path(args.out_dir).resolve(),
            project_name=args.project_name,
        )
    else:
        out = run_full_regression_suite(Path(args.project_dir).resolve())

    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
