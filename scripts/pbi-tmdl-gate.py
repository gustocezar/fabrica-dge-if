#!/usr/bin/env python3
"""Power BI-as-Code Governance Gate (PBIP + TMDL + Schema Oficial PBIR 2.15).

Valida estrutura PBIP (database.tmdl, report.json, pages.json, page.json e
visuals/*/visual.json), encoding TMDL, anti-patterns DAX críticos e integridade
referencial completa (incl. mapa de uso Medida -> Visuais estilo TrailsBI).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

TIME_INTEL_RE = re.compile(r"\b(TOTALYTD|DATESYTD|SAMEPERIODLASTYEAR|DATEADD|PREVIOUSMONTH|PREVIOUSYEAR)\s*\(", re.I)
MEASURE_HEADER_RE = re.compile(r"^[ \t]*measure\s+(?:'([^']+)'|([^\s=]+))\s*=\s*(.*)$")
SECRET_RE = re.compile(r"(dapi[a-f0-9]{16,}|Password\s*=\s*[^;\s]+|AccountKey\s*=)", re.I)


def strip_dax_strings(expr: str) -> str:
    return re.sub(r'"[^"]*"', '""', expr)


def _extract_measure_refs_from_visual(vdata: dict) -> list[str]:
    refs: list[str] = []
    qs = vdata.get("visual", {}).get("query", {}).get("queryState", {})
    for bucket in qs.values():
        if not isinstance(bucket, dict):
            continue
        for proj in bucket.get("projections", []):
            m = proj.get("field", {}).get("Measure")
            if isinstance(m, dict) and m.get("Property"):
                refs.append(str(m["Property"]))
    return refs


def validate_pbip(project_dir: Path, strict: bool = False) -> dict:
    findings: list[dict] = []

    if not project_dir.exists():
        return {"ok": False, "project_dir": str(project_dir), "findings": [{"severity": "CRITICAL", "rule": "PBIP_MISSING", "message": "Diretório PBIP não encontrado."}]}

    if not list(project_dir.glob("*.pbip")):
        findings.append({"severity": "CRITICAL", "rule": "PBIP_ROOT", "message": "Arquivo *.pbip ausente na raiz do projeto BI."})

    sem_dirs = [p for p in project_dir.iterdir() if p.is_dir() and p.name.endswith(".SemanticModel")]
    rep_dirs = [p for p in project_dir.iterdir() if p.is_dir() and p.name.endswith(".Report")]

    if not sem_dirs:
        findings.append({"severity": "CRITICAL", "rule": "SEMANTIC_MODEL_MISSING", "message": "Pasta *.SemanticModel ausente."})
    if not rep_dirs:
        findings.append({"severity": "CRITICAL", "rule": "REPORT_MISSING", "message": "Pasta *.Report ausente."})

    measures: dict[str, dict] = {}
    has_date_table = False
    uses_time_intel = False
    tmdl_files: list[Path] = []

    for sem in sem_dirs:
        def_dir = sem / "definition"
        if not def_dir.exists():
            findings.append({"severity": "CRITICAL", "rule": "TMDL_DEF_MISSING", "message": f"Pasta definition/ ausente em {sem.name}."})
            continue
        if not (def_dir / "database.tmdl").exists():
            findings.append({"severity": "WARN", "rule": "TMDL_DATABASE_MISSING", "target": sem.name, "message": "database.tmdl ausente em SemanticModel/definition/."})
        tmdl_files.extend(sorted(def_dir.rglob("*.tmdl")))

    for tmdl in tmdl_files:
        rel = tmdl.relative_to(project_dir).as_posix()
        raw_bytes = tmdl.read_bytes()
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            findings.append({"severity": "ERROR", "rule": "TMDL_UTF8_BOM", "target": rel, "message": "Arquivo TMDL contém UTF-8 BOM."})
        if b"\r\n" in raw_bytes and b"\n" in raw_bytes.replace(b"\r\n", b""):
            findings.append({"severity": "ERROR", "rule": "TMDL_MIXED_EOL", "target": rel, "message": "Quebras de linha mistas (CRLF + LF) detectadas no TMDL."})

        text = raw_bytes.decode("utf-8", errors="replace")
        if SECRET_RE.search(text):
            findings.append({"severity": "CRITICAL", "rule": "HARDCODED_SECRET", "target": rel, "message": "Possível credencial ou PAT hardcoded detectado em arquivo TMDL."})
        if re.search(r"dataCategory:\s*Time\b", text):
            has_date_table = True
        if re.search(r"crossFilteringBehavior:\s*bothDirections\b", text):
            findings.append({"severity": "WARN", "rule": "BIDIRECTIONAL_REL", "target": rel, "message": "Relacionamento bidirecional detectado."})

        lines = text.splitlines()
        i = 0
        while i < len(lines):
            m = MEASURE_HEADER_RE.match(lines[i])
            if not m:
                i += 1
                continue
            m_name = (m.group(1) or m.group(2) or "").strip()
            expr_parts = [m.group(3).strip()]
            base_indent = len(lines[i]) - len(lines[i].lstrip(" \t"))
            has_format = False
            j = i + 1
            while j < len(lines):
                nxt = lines[j]
                if nxt.strip() == "":
                    j += 1
                    continue
                nxt_indent = len(nxt) - len(nxt.lstrip(" \t"))
                if nxt_indent <= base_indent:
                    break
                stripped = nxt.strip()
                if stripped.startswith("formatString:"):
                    has_format = True
                elif not any(stripped.startswith(k) for k in ("displayFolder:", "lineageTag:", "annotation ", "description:")):
                    expr_parts.append(stripped)
                j += 1

            expr = " ".join(p for p in expr_parts if p)
            clean_expr = strip_dax_strings(expr)
            measures[m_name] = {"file": rel, "expression": expr, "has_format": has_format}

            if TIME_INTEL_RE.search(clean_expr):
                uses_time_intel = True
            if re.search(r"(?<![/<>])/(?![/*])", clean_expr):
                findings.append({"severity": "ERROR", "rule": "DAX_BARE_DIVIDE", "target": f"{rel}::{m_name}", "message": "Uso de '/' direto em medida DAX — substitua por DIVIDE(num, den, 0)."})
            if re.search(r"\bFORMAT\s*\(", clean_expr, re.I):
                findings.append({"severity": "ERROR", "rule": "DAX_FORMAT_IN_MEASURE", "target": f"{rel}::{m_name}", "message": "FORMAT() dentro de medida quebra ordenação/totais — use formatString."})
            if re.search(r"\bEARLIER\s*\(", clean_expr, re.I):
                findings.append({"severity": "ERROR", "rule": "DAX_EARLIER_IN_MEASURE", "target": f"{rel}::{m_name}", "message": "EARLIER() não é válido em medidas DAX."})
            if re.search(r"\bSUM\s*\(\s*\[", clean_expr, re.I):
                findings.append({"severity": "ERROR", "rule": "DAX_SUM_OF_MEASURE", "target": f"{rel}::{m_name}", "message": "SUM([medida]) é inválido em DAX."})
            if not has_format:
                findings.append({"severity": "ERROR" if strict else "WARN", "rule": "DAX_MISSING_FORMAT_STRING", "target": f"{rel}::{m_name}", "message": "Medida sem formatString definido no TMDL."})
            i = j

    if uses_time_intel and not has_date_table:
        findings.append({"severity": "CRITICAL", "rule": "MISSING_DATE_TABLE", "message": "Time Intelligence DAX detectado sem tabela de datas marcada (dataCategory: Time)."})

    # Validate official Microsoft PBIR structure & measure usage lineage
    pages_count = 0
    visuals_count = 0
    measure_usage: Counter = Counter()

    for rep in rep_dirs:
        pbir = rep / "definition.pbir"
        if not pbir.exists():
            findings.append({"severity": "CRITICAL", "rule": "PBIR_MISSING", "target": rep.name, "message": "definition.pbir ausente."})
        else:
            try:
                json.loads(pbir.read_text(encoding="utf-8"))
            except Exception as exc:
                findings.append({"severity": "CRITICAL", "rule": "PBIR_INVALID_JSON", "target": pbir.name, "message": f"definition.pbir inválido: {exc}"})

        pages_root = rep / "definition" / "pages"
        if pages_root.exists():
            if not (pages_root / "pages.json").exists():
                findings.append({"severity": "WARN", "rule": "PBIR_PAGES_META_MISSING", "target": rep.name, "message": "definition/pages/pages.json ausente."})

            for page_json in sorted(pages_root.rglob("page.json")):
                pages_count += 1
                rel = page_json.relative_to(project_dir).as_posix()
                try:
                    pdata = json.loads(page_json.read_text(encoding="utf-8"))
                except Exception as exc:
                    findings.append({"severity": "CRITICAL", "rule": "PBIR_PAGE_INVALID_JSON", "target": rel, "message": f"JSON inválido: {exc}"})
                    continue
                # Backward-compatible inline visuals if present
                for vis in pdata.get("visuals", []):
                    visuals_count += 1
                    m_ref = vis.get("measure")
                    if m_ref:
                        if m_ref not in measures:
                            findings.append({"severity": "ERROR", "rule": "PBIR_BROKEN_MEASURE_REF", "target": f"{rel}::{vis.get('id', '?')}", "message": f"Visual referencia medida inexistente no TMDL: '{m_ref}'."})
                        else:
                            measure_usage[m_ref] += 1

            for vis_json in sorted(pages_root.rglob("visual.json")):
                visuals_count += 1
                rel = vis_json.relative_to(project_dir).as_posix()
                try:
                    vdata = json.loads(vis_json.read_text(encoding="utf-8"))
                except Exception as exc:
                    findings.append({"severity": "CRITICAL", "rule": "PBIR_VISUAL_INVALID_JSON", "target": rel, "message": f"JSON inválido: {exc}"})
                    continue
                for m_ref in _extract_measure_refs_from_visual(vdata):
                    if m_ref not in measures:
                        findings.append({
                            "severity": "ERROR",
                            "rule": "PBIR_BROKEN_MEASURE_REF",
                            "target": f"{rel}::{vdata.get('name', '?')}",
                            "message": f"visual.json referencia medida inexistente no TMDL: '{m_ref}'.",
                        })
                    else:
                        measure_usage[m_ref] += 1

    blocking = [f for f in findings if f["severity"] in ("CRITICAL", "ERROR")]
    return {
        "ok": len(blocking) == 0,
        "project_dir": str(project_dir),
        "tmdl_files_count": len(tmdl_files),
        "measures_count": len(measures),
        "has_date_table": has_date_table,
        "pages_count": pages_count,
        "visuals_count": visuals_count,
        "measure_usage": dict(measure_usage),
        "unused_measures": [m for m in measures if measure_usage[m] == 0],
        "blocking_errors": len(blocking),
        "warnings": len(findings) - len(blocking),
        "findings": findings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Power BI-as-Code Governance Gate (PBIP + TMDL + PBIR 2.15)")
    parser.add_argument("--project-dir", default="bi/orders_executive")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()

    result = validate_pbip(Path(args.project_dir).resolve(), strict=args.strict)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
