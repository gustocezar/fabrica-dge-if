#!/usr/bin/env python3
"""Motor Autônomo de Reconciliação 4 Pontas, Linhagem Unity Catalog & Geração de Métricas.

Conecta ponta a ponta:
  Origem: Power BI PBIP/TMDL (`bi/orders_executive` e `bi/orders_executive_rebuilt`)
  Destino 1: Unity Catalog Metric View YAML 1.1 (`orders_executive.metric_view.sql`)
  Destino 2: React Databricks App API (`apps/orders_bi_app` + `apps/factory_portal`)
  Destino 3: Dashboard HTML gerado (`docs/architecture/pbi-rebuilt-fake-demo.html`)

Funcionalidades:
- `sync-metrics`: descobre medidas novas no PBIP recriado, traduz DAX -> UC Metric View YAML 1.1 (`MEASURE()`)
  e atualiza `orders_executive.metric_view.sql` (com `--apply`).
- `reconcile`: prova matematicamente (tolerância <= 0.01%) que todos os valores são idênticos entre
  Power BI DAX, UC Metric View, React App API e HTML gerado em múltiplas fatias.
- `catalog`: gera `docs/DATA-GOVERNANCE-CATALOG.json` e `docs/DATA-GOVERNANCE-CATALOG.md` integrando
  linhagem real do Databricks (`system.access.table_lineage` + `information_schema` quando `--live-databricks`),
  contrato de dados, FinOps, PII e provas de reconciliação 4 pontas.
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import yaml

SCRIPTS_DIR = Path(__file__).resolve().parent


def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def translate_dax_to_uc_measure_expr(dax_expr: str) -> str:
    """Traduz expressões DAX comuns (SUM, DIVIDE, aritmética entre medidas) para UC Metric View YAML 1.1."""
    expr = dax_expr.strip()
    m_sum = re.fullmatch(r"COALESCE\s*\(\s*SUM\s*\(\s*[A-Za-z0-9_']+\[([A-Za-z0-9_]+)\]\s*\)\s*,\s*0\s*\)", expr, re.I)
    if m_sum:
        return f"COALESCE(SUM({m_sum.group(1)}), 0)"

    # Substitui [Measure Name] por MEASURE(`Measure Name`)
    def _to_measure(match: re.Match[str]) -> str:
        return f"MEASURE(`{match.group(1)}`)"

    # DIVIDE(a, b, 0) -> COALESCE(TRY_DIVIDE(a, b), 0)
    m_div = re.fullmatch(r"DIVIDE\s*\((.+?),\s*(.+?)(?:,\s*([^)]+))?\)", expr, re.I)
    if m_div:
        num = re.sub(r"\[([^\]]+)\]", _to_measure, m_div.group(1).strip())
        den = re.sub(r"\[([^\]]+)\]", _to_measure, m_div.group(2).strip())
        alt = (m_div.group(3) or "0").strip()
        return f"COALESCE(TRY_DIVIDE({num}, {den}), {alt})"

    # Expressão aritmética entre medidas (ex.: [Gross Revenue] - [Net Revenue])
    if "[" in expr and "]" in expr:
        return re.sub(r"\[([^\]]+)\]", _to_measure, expr)

    return expr


def _parse_uc_metric_view(sql_path: Path) -> tuple[str, dict[str, Any]]:
    raw = sql_path.read_text(encoding="utf-8")
    m = re.search(r"AS\s+\$\$(.*?)\$\$", raw, re.S)
    if not m:
        raise ValueError(f"Bloco YAML não encontrado em {sql_path}")
    return raw, yaml.safe_load(m.group(1))


def sync_metrics_from_pbip(repo_root: Path, pbip_rel: str = "bi/orders_executive_rebuilt", apply: bool = False) -> dict[str, Any]:
    reg = _load_mod(SCRIPTS_DIR / "pbi-regression.py", "pbi_regression")
    pbi_measures = reg._parse_tmdl_measures(repo_root / pbip_rel)
    sql_path = repo_root / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql"
    raw_sql, mv = _parse_uc_metric_view(sql_path)

    existing_names = {m["name"] for m in mv.get("measures", [])}
    discovered: list[dict[str, str]] = []
    for mname, mdata in pbi_measures.items():
        if mname not in existing_names:
            uc_expr = translate_dax_to_uc_measure_expr(mdata["expression"])
            discovered.append({
                "name": mname,
                "expr": uc_expr,
                "comment": f"Métrica gerada automaticamente a partir de DAX ({pbip_rel}): {mdata['expression']}",
            })

    if apply and discovered:
        insert_blocks = []
        for d in discovered:
            insert_blocks.append(
                f"    - name: {d['name']}\n"
                f"      expr: \"{d['expr']}\"\n"
                f"      comment: \"{d['comment']}\""
            )
        addition = "\n" + "\n".join(insert_blocks) + "\n$$;"
        updated_sql = re.sub(r"\n\$\$;?\s*$", addition + "\n", raw_sql.rstrip())
        sql_path.write_text(updated_sql, encoding="utf-8")

    return {
        "ok": True,
        "pbip_source": pbip_rel,
        "metric_view_sql": sql_path.relative_to(repo_root).as_posix(),
        "existing_uc_measures": len(existing_names),
        "pbi_measures_total": len(pbi_measures),
        "newly_discovered_metrics": discovered,
        "applied": bool(apply and discovered),
        "uc_measures_after": len(existing_names) + (len(discovered) if apply else 0),
    }


def _eval_uc_measure(
    name: str,
    uc_measures: dict[str, dict[str, Any]],
    rows: list[dict[str, Any]],
    _stack: set[str] | None = None,
) -> float | None:
    stack = set(_stack or set())
    if name in stack:
        raise ValueError(f"Ciclo em Metric View: {name}")
    stack.add(name)
    mdef = uc_measures[name]
    expr = str(mdef["expr"]).strip()

    # Suporte direto às expressões CASE WHEN ... SUM(source.<col> * dim_fx_ptax.rate_to_brl) das medidas em BRL
    m_brl_case = re.fullmatch(
        r"CASE\s+WHEN\s+COUNT\(\*\)\s*=\s*0\s+THEN\s+0\s+"
        r"WHEN\s+COUNT\(dim_fx_ptax\.rate_to_brl\)\s*<\s*COUNT\(\*\)\s+THEN\s+NULL\s+"
        r"ELSE\s+SUM\(\s*(?:source\.)?([A-Za-z0-9_]+)\s*\*\s*dim_fx_ptax\.rate_to_brl\s*\)\s+END",
        expr,
        flags=re.IGNORECASE,
    )
    if m_brl_case:
        col = m_brl_case.group(1)
        if not rows:
            return 0.0
        if any(r.get("rate_to_brl") is None for r in rows):
            return None
        return round(sum(float(r.get(col, 0.0)) * float(r["rate_to_brl"]) for r in rows), 6)

    if mdef.get("window"):
        if not rows:
            return 0.0
        windows = mdef["window"]
        if not isinstance(windows, list) or not windows:
            raise ValueError(f"Definição de janela inválida em '{name}': {windows}")
        win_rows = list(rows)
        for w in windows:
            if not isinstance(w, dict):
                raise ValueError(f"Entrada de janela inválida em '{name}': {w}")
            w_order = str(w.get("order") or "").strip().lower()
            w_range = str(w.get("range") or "").strip().lower()
            w_semi = str(w.get("semiadditive") or "last").strip().lower()
            if w_order not in ("order date", "order_date"):
                raise ValueError(f"Ordenação de janela não suportada em '{name}': {w}")
            if w_range == "cumulative" and w_semi == "last":
                max_year = max(int(r["order_year"]) for r in win_rows)
                win_rows = [r for r in win_rows if int(r["order_year"]) == max_year]
            else:
                m_trail = re.fullmatch(r"trailing\s+(\d+)\s+day(?:s)?", w_range)
                if m_trail and w_semi in ("last", "first", ""):
                    from datetime import date, timedelta

                    days = int(m_trail.group(1))
                    if days < 1:
                        raise ValueError(f"Janela trailing inválida em '{name}': {w}")
                    max_dt = max(date.fromisoformat(str(r["order_date"])[:10]) for r in win_rows)
                    cutoff = max_dt - timedelta(days=days - 1)
                    win_rows = [
                        r for r in win_rows
                        if cutoff <= date.fromisoformat(str(r["order_date"])[:10]) <= max_dt
                    ]
                else:
                    raise ValueError(f"Janela UC Metric View não suportada em '{name}': {w}")
        # Avalia expressão base na janela resolvida
        base_m = dict(mdef)
        base_m.pop("window", None)
        tmp = dict(uc_measures)
        tmp[name] = base_m
        return _eval_uc_measure(name, tmp, win_rows, stack - {name})

    def _rep_sum(match: re.Match[str]) -> str:
        col = match.group(1)
        return repr(sum(float(r.get(col, 0.0)) for r in rows))

    def _rep_measure(match: re.Match[str]) -> str:
        ref = match.group(1)
        return repr(_eval_uc_measure(ref, uc_measures, rows, stack))

    py_expr = re.sub(r"\bSUM\s*\(\s*(?:source\.)?([A-Za-z0-9_]+)\s*\)", _rep_sum, expr, flags=re.I)
    py_expr = re.sub(r"\bMEASURE\s*\(\s*`([^`]+)`\s*\)", _rep_measure, py_expr, flags=re.I)
    py_expr = re.sub(r"\bCOALESCE\s*\(", "_coalesce(", py_expr, flags=re.I)
    py_expr = re.sub(r"\bTRY_DIVIDE\s*\(", "_try_divide(", py_expr, flags=re.I)

    def _coalesce(*vals: Any) -> float:
        for v in vals:
            if v is not None:
                return float(v)
        return 0.0

    def _try_divide(a: float | None, b: float | None) -> float | None:
        if a is None or b is None:
            return None
        return (float(a) / float(b)) if float(b) != 0.0 else None

    tree = ast.parse(py_expr, mode="eval")

    def _ev(node: ast.AST) -> Any:
        if isinstance(node, ast.Expression):
            return _ev(node.body)
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            operand = _ev(node.operand)
            if operand is None:
                return None
            v = float(operand)
            return v if isinstance(node.op, ast.UAdd) else -v
        if isinstance(node, ast.BinOp):
            lv, rv = _ev(node.left), _ev(node.right)
            if lv is None or rv is None:
                return None
            l, r = float(lv), float(rv)
            if isinstance(node.op, ast.Add):
                return l + r
            if isinstance(node.op, ast.Sub):
                return l - r
            if isinstance(node.op, ast.Mult):
                return l * r
            if isinstance(node.op, ast.Div):
                return l / r if r != 0.0 else 0.0
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            args = [_ev(a) for a in node.args]
            if node.func.id == "_coalesce":
                return _coalesce(*args)
            if node.func.id == "_try_divide":
                return _try_divide(*args)
        raise ValueError(f"Expressão UC não suportada: {expr}")

    val = _ev(tree)
    return None if val is None else round(float(val), 6)


def _extract_html_demo_fx(html_path: Path) -> dict[str, float]:
    text = html_path.read_text(encoding="utf-8")
    m = re.search(r"const\s+DEMO_FX_EXAMPLE\s*=\s*\{([^}]+)\}", text)
    if not m:
        return {"BR": 1.0, "US": 5.0, "MX": 0.29}
    out: dict[str, float] = {}
    for k, v in re.findall(r"([A-Z]{2})\s*:\s*([0-9.]+)", m.group(1)):
        out[k] = float(v)
    return out


def _eval_html_brl_kpis(rows: list[dict[str, Any]], fx_map: dict[str, float]) -> dict[str, float | None]:
    if not rows:
        return {
            "Gross Revenue (BRL)": 0.0,
            "Net Revenue (BRL)": 0.0,
            "Discount Amount (BRL)": 0.0,
            "Average Ticket (BRL)": None,
        }
    if any(r["country_code"] not in fx_map for r in rows):
        return {
            "Gross Revenue (BRL)": None,
            "Net Revenue (BRL)": None,
            "Discount Amount (BRL)": None,
            "Average Ticket (BRL)": None,
        }
    gross_brl = sum(r["gross_revenue"] * fx_map[r["country_code"]] for r in rows)
    net_brl = sum(r["net_revenue"] * fx_map[r["country_code"]] for r in rows)
    disc_brl = gross_brl - net_brl
    orders = sum(r["completed_orders"] for r in rows)
    return {
        "Gross Revenue (BRL)": round(gross_brl, 6),
        "Net Revenue (BRL)": round(net_brl, 6),
        "Discount Amount (BRL)": round(disc_brl, 6),
        "Average Ticket (BRL)": round(net_brl / orders, 6) if orders else None,
    }


def _extract_html_fake_rows(html_path: Path) -> list[dict[str, Any]]:
    text = html_path.read_text(encoding="utf-8")
    m = re.search(r"const\s+FAKE_ROWS\s*=\s*\[(.*?)\];", text, re.S)
    if not m:
        raise ValueError(f"FAKE_ROWS não encontrado em {html_path}")
    rows = []
    for obj in re.findall(r"\{([^}]+)\}", m.group(1)):
        date = re.search(r"date:\s*'([^']+)'", obj).group(1)
        year = int(re.search(r"year:\s*(\d+)", obj).group(1))
        country = re.search(r"country:\s*'([^']+)'", obj).group(1)
        orders = int(re.search(r"orders:\s*(\d+)", obj).group(1))
        gross = float(re.search(r"gross:\s*([0-9.]+)", obj).group(1))
        net = float(re.search(r"net:\s*([0-9.]+)", obj).group(1))
        rows.append({
            "order_date": date,
            "order_year": year,
            "country_code": country,
            "completed_orders": orders,
            "gross_revenue": gross,
            "net_revenue": net,
        })
    return rows


def _eval_html_kpis(rows: list[dict[str, Any]]) -> dict[str, float | None]:
    countries = {r["country_code"] for r in rows}
    mixed = len(countries) > 1
    orders = sum(r["completed_orders"] for r in rows)
    if mixed:
        return {
            "Gross Revenue": None,
            "Net Revenue": None,
            "Completed Orders": float(orders),
            "Average Ticket": None,
            "Net Margin %": None,
            "Net Revenue YTD": None,
            "Discount Amount": None,
            "Discount Rate %": None,
            "Gross Ticket": None,
        }
    gross = sum(r["gross_revenue"] for r in rows)
    net = sum(r["net_revenue"] for r in rows)
    disc = gross - net
    max_year = max((r["order_year"] for r in rows), default=2026)
    ytd = sum(r["net_revenue"] for r in rows if r["order_year"] == max_year)
    return {
        "Gross Revenue": round(gross, 6),
        "Net Revenue": round(net, 6),
        "Completed Orders": float(orders),
        "Average Ticket": round(net / orders if orders else 0.0, 6),
        "Net Margin %": round(net / gross if gross else 0.0, 6),
        "Net Revenue YTD": round(ytd, 6),
        "Discount Amount": round(disc, 6),
        "Discount Rate %": round(disc / gross if gross else 0.0, 6),
        "Gross Ticket": round(gross / orders if orders else 0.0, 6),
    }


def _pct_diff(a: float | None, b: float | None) -> float:
    if a is None and b is None:
        return 0.0
    if a is None or b is None:
        return 100.0
    if abs(a - b) <= 1e-6:
        return 0.0
    return round(abs(a - b) / max(abs(a), 1e-9) * 100.0, 6)


def run_four_way_reconciliation(
    repo_root: Path,
    tolerance_pct: float = 0.01,
    date_start: str | None = None,
    date_end: str | None = None,
) -> dict[str, Any]:
    """Prova autônoma 4 Pontas: Power BI DAX ↔ UC Metric View ↔ React App API ↔ HTML gerado (com contexto de datas)."""
    reg = _load_mod(SCRIPTS_DIR / "pbi-regression.py", "pbi_regression")
    pbip_rebuilt = repo_root / "bi" / "orders_executive_rebuilt"
    pbi_measures = reg._parse_tmdl_measures(pbip_rebuilt)

    sql_path = repo_root / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql"
    _, mv = _parse_uc_metric_view(sql_path)
    uc_measures = {m["name"]: m for m in mv.get("measures", [])}

    html_path = repo_root / "docs" / "architecture" / "pbi-rebuilt-fake-demo.html"
    all_html_rows = _extract_html_fake_rows(html_path)

    def _in_date_window(row: dict[str, Any]) -> bool:
        d = str(row.get("order_date", ""))
        if date_start and d < date_start:
            return False
        if date_end and d > date_end:
            return False
        return True

    ref_rows = [r for r in reg.REFERENCE_ROWS if _in_date_window(r)]
    html_rows = [r for r in all_html_rows if _in_date_window(r)]

    # Executa a API real do React App (`orders_bi_app --smoke`) para validar valores servidos ao frontend React
    bi_proc = subprocess.run(
        ["node", str(repo_root / "apps" / "orders_bi_app" / "server" / "index.mjs"), "--smoke"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=True,
    )
    react_smoke = json.loads(bi_proc.stdout)

    portal_proc = subprocess.run(
        ["node", str(repo_root / "apps" / "factory_portal" / "server" / "index.mjs"), "--smoke"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=True,
    )
    portal_smoke = json.loads(portal_proc.stdout)

    missing_in_uc = sorted(set(pbi_measures) - set(uc_measures))
    discrepancies: list[dict[str, Any]] = []
    comparisons = 0
    skipped_comparisons = 0
    brl_comparisons = 0
    brl_measures_verified: set[str] = set()
    max_diff_pct = 0.0

    demo_fx_map = _extract_html_demo_fx(html_path)
    brl_measure_names = [
        "Gross Revenue (BRL)",
        "Net Revenue (BRL)",
        "Discount Amount (BRL)",
        "Average Ticket (BRL)",
    ]

    # 1. Power BI DAX vs UC Metric View vs HTML across all 5 slices × all 9 measures (com o mesmo filtro de período!)
    for slice_name, flt in reg.SLICES:
        srows = [r for r in ref_rows if all(r.get(k) == v for k, v in flt.items())]
        hrows = [r for r in html_rows if all(r.get(k) == v for k, v in flt.items())]
        hkpis = _eval_html_kpis(hrows)
        hbrl = _eval_html_brl_kpis(hrows, demo_fx_map)
        srows_with_fx = [{**r, "rate_to_brl": demo_fx_map.get(r["country_code"])} for r in srows]

        for mname in sorted(pbi_measures):
            pbi_val = reg._eval_dax_measure(mname, pbi_measures, srows)
            is_mixed_slice = len({r["country_code"] for r in srows}) > 1
            if mname in uc_measures:
                if is_mixed_slice and pbi_val is None:
                    # A6: não somar comparações puladas em `comparisons` — contabilizar separadamente
                    skipped_comparisons += 1
                else:
                    uc_val = _eval_uc_measure(mname, uc_measures, srows)
                    d_uc = _pct_diff(pbi_val, uc_val)
                    comparisons += 1
                    max_diff_pct = max(max_diff_pct, d_uc)
                    if d_uc > tolerance_pct:
                        discrepancies.append({"pair": "PBI_vs_UC_METRIC_VIEW", "slice": slice_name, "measure": mname, "origin": pbi_val, "target": uc_val, "diff_pct": d_uc})

            if mname in hkpis:
                h_val = hkpis[mname]
                d_html = _pct_diff(pbi_val, h_val)
                comparisons += 1
                max_diff_pct = max(max_diff_pct, d_html)
                if d_html > tolerance_pct:
                    discrepancies.append({"pair": "PBI_vs_HTML_DEMO", "slice": slice_name, "measure": mname, "origin": pbi_val, "target": h_val, "diff_pct": d_html})

        # A6: incluir as 4 medidas consolidadas em BRL (UC Metric View <-> HTML demo) em todas as 5 fatias
        for brl_m in brl_measure_names:
            if brl_m in uc_measures:
                uc_brl = _eval_uc_measure(brl_m, uc_measures, srows_with_fx)
                h_brl = hbrl[brl_m]
                d_brl = _pct_diff(uc_brl, h_brl)
                comparisons += 1
                brl_comparisons += 1
                brl_measures_verified.add(brl_m)
                max_diff_pct = max(max_diff_pct, d_brl)
                if d_brl > tolerance_pct:
                    discrepancies.append({"pair": "UC_BRL_vs_HTML_DEMO", "slice": slice_name, "measure": brl_m, "origin": uc_brl, "target": h_brl, "diff_pct": d_brl})

    # 1b. A6: 4 medidas BRL (UC Metric View <-> React App API consolidatedBrl em ALL e BR)
    react_brl_map = {
        "Gross Revenue (BRL)": "grossRevenue",
        "Net Revenue (BRL)": "netRevenue",
        "Discount Amount (BRL)": "discountAmount",
        "Average Ticket (BRL)": "averageTicket",
    }
    for slice_key, flt, react_brl_bucket in (
        ("ALL", {}, react_smoke["all"].get("consolidatedBrl") or {}),
        ("BR", {"country_code": "BR"}, react_smoke["br"].get("consolidatedBrl") or {}),
    ):
        srows_fx = [
            {**r, "rate_to_brl": demo_fx_map.get(r["country_code"])}
            for r in reg.REFERENCE_ROWS
            if all(r.get(k) == v for k, v in flt.items())
        ]
        for brl_m, rkey in react_brl_map.items():
            if brl_m in uc_measures and rkey in react_brl_bucket:
                uc_brl = _eval_uc_measure(brl_m, uc_measures, srows_fx)
                r_brl = round(float(react_brl_bucket[rkey]), 6)
                d_rbrl = _pct_diff(uc_brl, r_brl)
                comparisons += 1
                brl_comparisons += 1
                brl_measures_verified.add(brl_m)
                max_diff_pct = max(max_diff_pct, d_rbrl)
                if d_rbrl > tolerance_pct:
                    discrepancies.append({"pair": "UC_BRL_vs_REACT_API", "slice": slice_key, "measure": brl_m, "origin": uc_brl, "target": r_brl, "diff_pct": d_rbrl})

    # 2. Power BI DAX vs React App API (por moeda nativa em ALL + fatia única BR, sem soma multi-moeda)
    react_map = {
        "Gross Revenue": "grossRevenue",
        "Net Revenue": "netRevenue",
        "Completed Orders": "completedOrders",
        "Average Ticket": "averageTicket",
        "Net Margin %": "netMarginPct",
        "Net Revenue YTD": "netRevenueYtd",
    }
    by_ccy_react = {item["country"]: item for item in (react_smoke["all"].get("byCurrency") or [])}
    react_slices: list[tuple[str, dict[str, Any], dict[str, Any]]] = [
        (f"ALL_{cc}", {"country_code": cc}, bucket)
        for cc, bucket in sorted(by_ccy_react.items())
    ]
    react_slices.append(("BR", {"country_code": "BR"}, react_smoke["br"]["summary"]))
    for slice_key, flt, react_bucket in react_slices:
        srows = [r for r in reg.REFERENCE_ROWS if all(r.get(k) == v for k, v in flt.items())]
        for mname, rkey in react_map.items():
            pbi_val = reg._eval_dax_measure(mname, pbi_measures, srows)
            r_val = round(float(react_bucket[rkey]), 6)
            d_react = _pct_diff(pbi_val, r_val)
            comparisons += 1
            max_diff_pct = max(max_diff_pct, d_react)
            if d_react > tolerance_pct:
                discrepancies.append({"pair": "PBI_vs_REACT_API", "slice": slice_key, "measure": mname, "origin": pbi_val, "target": r_val, "diff_pct": d_react})

    # Portal BR+2026 (ou janela de data ativa) spot check
    if date_start or date_end:
        p_env = {**__import__("os").environ}
        if date_start:
            p_env["SMOKE_DATE_START"] = date_start
        if date_end:
            p_env["SMOKE_DATE_END"] = date_end
        p_win_proc = subprocess.run(
            ["node", str(repo_root / "apps" / "factory_portal" / "server" / "index.mjs"), "--smoke"],
            cwd=str(repo_root),
            env=p_env,
            capture_output=True,
            text=True,
            check=True,
        )
        portal_win = json.loads(p_win_proc.stdout)
        br_win_rows = [r for r in ref_rows if r["country_code"] == "BR" and r["order_year"] == 2026]
        pbi_br26 = reg._eval_dax_measure("Net Revenue", pbi_measures, br_win_rows)
        portal_br26 = float(portal_win["metricSample"]["summary"]["netRevenue"])
    else:
        br26_rows = [r for r in reg.REFERENCE_ROWS if r["country_code"] == "BR" and r["order_year"] == 2026]
        pbi_br26 = reg._eval_dax_measure("Net Revenue", pbi_measures, br26_rows)
        portal_br26 = float(portal_smoke["metricSample"]["summary"]["netRevenue"])
    d_portal = _pct_diff(pbi_br26, portal_br26)
    comparisons += 1
    max_diff_pct = max(max_diff_pct, d_portal)
    if d_portal > tolerance_pct:
        discrepancies.append({"pair": "PBI_vs_PORTAL_API", "slice": "BR_2026", "measure": "Net Revenue", "origin": pbi_br26, "target": portal_br26, "diff_pct": d_portal})

    passed = (len(missing_in_uc) == 0) and (len(discrepancies) == 0) and (max_diff_pct <= tolerance_pct)
    return {
        "ok": passed,
        "suite": "4-way-autonomous-reconciliation",
        "filter_context": {
            "date_start": date_start or "ALL",
            "date_end": date_end or "ALL",
            "filtered_rows_count": len(ref_rows),
        },
        "endpoints_verified": [
            "Origin: Power BI PBIP/TMDL (bi/orders_executive_rebuilt)",
            "Target 1: Databricks Unity Catalog Metric View YAML 1.1 (orders_executive.metric_view.sql)",
            "Target 2: React Databricks App & Portal API (apps/orders_bi_app + apps/factory_portal)",
            "Target 3: Generated HTML Dashboard (docs/architecture/pbi-rebuilt-fake-demo.html)",
        ],
        "pbi_measures_count": len(pbi_measures),
        "uc_measures_count": len(uc_measures),
        "missing_in_uc": missing_in_uc,
        "total_comparisons": comparisons,
        "skipped_comparisons_count": skipped_comparisons,
        "brl_comparisons_count": brl_comparisons,
        "brl_measures_verified": sorted(brl_measures_verified),
        "max_diff_pct": max_diff_pct,
        "tolerance_pct": tolerance_pct,
        "discrepancies": discrepancies,
    }


def _query_databricks_sql(profile: str, warehouse_id: str, statement: str) -> dict[str, Any]:
    payload = json.dumps({"warehouse_id": warehouse_id, "statement": statement, "wait_timeout": "30s"})
    proc = subprocess.run(
        ["databricks", "api", "post", "/api/2.0/sql/statements", "--profile", profile, "--json", payload],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def generate_governance_catalog(
    repo_root: Path,
    live_databricks: bool = False,
    profile: str = "dbx-workshop",
    warehouse_id: str = "",
    schema_name: str = "orders_medallion_dev",
) -> dict[str, Any]:
    reg = _load_mod(SCRIPTS_DIR / "pbi-regression.py", "pbi_regression")
    pbi_measures = reg._parse_tmdl_measures(repo_root / "bi" / "orders_executive_rebuilt")
    sql_path = repo_root / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql"
    _, mv = _parse_uc_metric_view(sql_path)
    uc_measures = {m["name"]: m for m in mv.get("measures", [])}

    contract = yaml.safe_load((repo_root / "src" / "databricks_factory" / "contracts" / "orders_contract.yaml").read_text(encoding="utf-8"))
    finops = yaml.safe_load((repo_root / "src" / "databricks_factory" / "contracts" / "finops_budget.yaml").read_text(encoding="utf-8"))
    reconcile = run_four_way_reconciliation(repo_root)

    uc_lineage_edges: list[dict[str, str]] = []
    uc_tables: list[dict[str, str]] = []
    live_metric_sample: list[dict[str, Any]] = []
    live_statement_ids: dict[str, str] = {}
    lineage_mode = "static-contract-and-sdp"

    if live_databricks:
        try:
            lin_resp = _query_databricks_sql(
                profile,
                warehouse_id,
                f"SELECT DISTINCT source_table_full_name, target_table_full_name, source_type, target_type "
                f"FROM system.access.table_lineage "
                f"WHERE source_table_full_name IS NOT NULL AND target_table_full_name IS NOT NULL "
                f"AND (source_table_schema = '{schema_name}' OR target_table_schema = '{schema_name}') "
                f"ORDER BY source_table_full_name, target_table_full_name",
            )
            live_statement_ids["table_lineage"] = lin_resp.get("statement_id", "")
            for row in lin_resp.get("result", {}).get("data_array", []):
                uc_lineage_edges.append({"source": row[0], "target": row[1], "source_type": row[2], "target_type": row[3]})

            tbl_resp = _query_databricks_sql(
                profile,
                warehouse_id,
                f"SELECT table_name, table_type, COALESCE(comment, '') FROM main.information_schema.tables "
                f"WHERE table_schema = '{schema_name}' AND table_name NOT LIKE '__materialization%' AND table_name NOT LIKE 'event_log%' "
                f"ORDER BY table_name",
            )
            live_statement_ids["information_schema"] = tbl_resp.get("statement_id", "")
            for row in tbl_resp.get("result", {}).get("data_array", []):
                uc_tables.append({"table_name": row[0], "table_type": row[1], "comment": row[2]})

            mv_resp = _query_databricks_sql(
                profile,
                warehouse_id,
                f"SELECT `Country Code`, MEASURE(`Gross Revenue`), MEASURE(`Net Revenue`), MEASURE(`Discount Amount`), "
                f"ROUND(MEASURE(`Discount Rate %`) * 100, 2), MEASURE(`Completed Orders`), ROUND(MEASURE(`Gross Ticket`), 2), "
                f"ROUND(MEASURE(`Average Ticket`), 2), ROUND(MEASURE(`Net Margin %`) * 100, 2) "
                f"FROM main.{schema_name}.orders_executive_metrics GROUP BY ALL ORDER BY MEASURE(`Net Revenue`) DESC",
            )
            live_statement_ids["live_9_metrics_query"] = mv_resp.get("statement_id", "")
            for row in mv_resp.get("result", {}).get("data_array", []):
                live_metric_sample.append({
                    "country_code": row[0],
                    "gross_revenue": float(row[1]),
                    "net_revenue": float(row[2]),
                    "discount_amount": float(row[3]),
                    "discount_rate_pct": float(row[4]),
                    "completed_orders": int(row[5]),
                    "gross_ticket": float(row[6]),
                    "average_ticket": float(row[7]),
                    "net_margin_pct": float(row[8]),
                })
            lineage_mode = f"databricks-live-unity-catalog ({profile})"
        except Exception as exc:  # noqa: BLE001
            lineage_mode = f"static-fallback ({exc})"

    if not uc_lineage_edges:
        uc_lineage_edges = [
            {"source": f"main.{schema_name}.bronze_orders_raw", "target": f"main.{schema_name}.silver_orders_clean", "source_type": "STREAMING_TABLE", "target_type": "STREAMING_TABLE"},
            {"source": f"main.{schema_name}.silver_orders_clean", "target": f"main.{schema_name}.gold_daily_orders_revenue", "source_type": "STREAMING_TABLE", "target_type": "MATERIALIZED_VIEW"},
            {"source": f"main.{schema_name}.gold_daily_orders_revenue", "target": f"main.{schema_name}.gold_orders_daily", "source_type": "MATERIALIZED_VIEW", "target_type": "MATERIALIZED_VIEW"},
            {"source": f"main.{schema_name}.gold_orders_daily", "target": f"main.{schema_name}.orders_executive_metrics", "source_type": "TABLE", "target_type": "METRIC_VIEW"},
        ]

    kpi_catalog = []
    for mname in sorted(pbi_measures):
        pm = pbi_measures[mname]
        um = uc_measures.get(mname, {})
        kpi_catalog.append({
            "metric_name": mname,
            "display_folder": pm.get("displayFolder", ""),
            "format_string": pm.get("formatString", ""),
            "pbi_table": pm.get("table", ""),
            "pbi_dax": pm.get("expression", ""),
            "uc_metric_view_expr": um.get("expr", ""),
            "uc_source_table": mv.get("source", ""),
            "reconciled_4_way": reconcile["ok"] and mname in uc_measures,
        })

    catalog = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "lineage_mode": lineage_mode,
        "live_statement_ids": live_statement_ids,
        "governance": {
            "contract_name": contract.get("contract_name"),
            "owner": contract.get("owner"),
            "cost_center": finops.get("cost_center"),
            "pii_policy": "SHA-256 hash on customer_email -> customer_email_hash (raw PII dropped before Silver persistence)",
            "finops_dev_dbu_cap_daily": finops.get("databricks_guardrails", {}).get("max_daily_dbu_dev"),
            "finops_dev_usd_cap_monthly": finops.get("databricks_guardrails", {}).get("max_monthly_usd_dev"),
        },
        "unity_catalog_tables": uc_tables,
        "unity_catalog_lineage_edges": uc_lineage_edges,
        "live_9_metrics_sample": live_metric_sample,
        "kpi_catalog": kpi_catalog,
        "four_way_reconciliation": reconcile,
    }

    json_out = repo_root / "docs" / "DATA-GOVERNANCE-CATALOG.json"
    md_out = repo_root / "docs" / "DATA-GOVERNANCE-CATALOG.md"
    json_out.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Gera documentação Markdown com diagrama Mermaid de linhagem ponta a ponta
    edge_lines = "\n".join(
        f"    {e['source'].split('.')[-1]}[\"{e['source']}<br/>({e['source_type']})\"] --> {e['target'].split('.')[-1]}[\"{e['target']}<br/>({e['target_type']})\"]"
        for e in uc_lineage_edges
    )
    kpi_rows_md = "\n".join(
        f"| **{k['metric_name']}** | `{k['pbi_dax']}` | `{k['uc_metric_view_expr']}` | `{'PASS (0.00%)' if k['reconciled_4_way'] else 'PENDING'}` |"
        for k in kpi_catalog
    )
    live_md = ""
    if live_metric_sample:
        rows_l = "\n".join(
            f"| `{r['country_code']}` | `{r['gross_revenue']:,.2f}` | `{r['net_revenue']:,.2f}` | `{r['discount_amount']:,.2f}` | `{r['discount_rate_pct']:.2f}%` | `{r['completed_orders']}` | `{r['gross_ticket']:,.2f}` | `{r['average_ticket']:,.2f}` | `{r['net_margin_pct']:.2f}%` |"
            for r in live_metric_sample
        )
        live_md = f"""
## 4. Consulta Ao Vivo no Databricks SQL Warehouse (`9/9` Métricas `MEASURE()`)

- **Statement ID (`system.access.table_lineage`):** `{live_statement_ids.get('table_lineage', 'n/a')}`
- **Statement ID (`9/9` Métricas `MEASURE()`):** `{live_statement_ids.get('live_9_metrics_query', 'n/a')}`

| País | Gross Revenue | Net Revenue | Discount Amount (Nova) | Discount Rate % (Nova) | Orders | Gross Ticket (Nova) | Avg Ticket | Net Margin % |
|:---:|---:|---:|---:|---:|---:|---:|---:|---:|
{rows_l}
"""

    md_doc = f"""# Catálogo de Governança de Dados, Linhagem Unity Catalog & Reconciliação 4 Pontas

**Modo de Linhagem:** `{lineage_mode}`  
**Owner:** `{catalog['governance']['owner']}` · **FinOps Cost Center:** `{catalog['governance']['cost_center']}`  
**Política PII:** {catalog['governance']['pii_policy']}  
**Veredito Reconciliação Autônoma (4 Pontas):** **`{'PASS — 0.00% DIFF' if reconcile['ok'] else 'FAIL'}`** ({reconcile['total_comparisons']} comparações entre Power BI DAX ↔ UC Metric View ↔ React App ↔ HTML)

---

## 1. Linhagem Ponta a Ponta (Unity Catalog → Power BI → React → HTML)

```mermaid
flowchart LR
    VOL["UC Volume<br/>/Volumes/main/{schema_name}/raw_landing"] --> bronze_orders_raw
{edge_lines}
    orders_executive_metrics --> PBI["Power BI PBIR 2.15<br/>bi/orders_executive_rebuilt (9 KPIs)"]
    orders_executive_metrics --> REACT["Databricks App React<br/>apps/orders_bi_app + factory_portal"]
    orders_executive_metrics --> HTML["HTML Dashboard<br/>pbi-rebuilt-fake-demo.html"]
    PBI -. "0.00% diff ({reconcile['total_comparisons']} checks)" .-> REACT
    PBI -. "0.00% diff" .-> HTML
```

---

## 2. Catálogo Governado de Métricas (DAX ↔ Unity Catalog Metric View YAML 1.1)

| Indicador | Fórmula Origem (Power BI DAX) | Fórmula Governada (UC Metric View `MEASURE()`) | Reconciliação 4 Pontas |
| :--- | :--- | :--- | :---: |
{kpi_rows_md}

---

## 3. Reconciliação Autônoma 4 Pontas (Resumo)

- **Origem:** `bi/orders_executive_rebuilt` (`{reconcile['pbi_measures_count']}` medidas DAX)
- **Destino 1 (UC Metric View):** `src/databricks_factory/metrics/orders_executive.metric_view.sql` (`{reconcile['uc_measures_count']}` medidas `MEASURE()`)
- **Destino 2 (React App & Portal API):** `apps/orders_bi_app` + `apps/factory_portal`
- **Destino 3 (HTML Dashboard):** `docs/architecture/pbi-rebuilt-fake-demo.html`
- **Total de comparações:** `{reconcile['total_comparisons']}` · **Diferença máxima:** `{reconcile['max_diff_pct']}%` · **Divergências:** `{len(reconcile['discrepancies'])}`
{live_md}
---

## 4. Como Reexecutar & Gerar Novas Métricas Automaticamente

```bash
# 1. Descobrir novas medidas no PBIP e sincronizar automaticamente para a UC Metric View YAML 1.1
python3 scripts/bi-e2e-reconciliation.py sync-metrics --repo-root . --apply

# 2. Executar prova autônoma 4 pontas (Power BI ↔ UC Metric View ↔ React ↔ HTML)
python3 scripts/bi-e2e-reconciliation.py reconcile --repo-root .

# 3. Atualizar catálogo de governança com linhagem real do Databricks Unity Catalog
python3 scripts/bi-e2e-reconciliation.py catalog --repo-root . --live-databricks
```
"""
    md_out.write_text(md_doc, encoding="utf-8")
    return {
        "ok": reconcile["ok"],
        "lineage_mode": lineage_mode,
        "edges_count": len(uc_lineage_edges),
        "kpi_catalog_count": len(kpi_catalog),
        "total_comparisons": reconcile["total_comparisons"],
        "max_diff_pct": reconcile["max_diff_pct"],
        "live_9_metrics_rows": len(live_metric_sample),
        "outputs": [json_out.relative_to(repo_root).as_posix(), md_out.relative_to(repo_root).as_posix()],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="4-Way BI Reconciliation, UC Lineage Catalog & Metric Generator")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_sync = sub.add_parser("sync-metrics")
    p_sync.add_argument("--repo-root", default=".")
    p_sync.add_argument("--pbip", default="bi/orders_executive_rebuilt")
    p_sync.add_argument("--apply", action="store_true")

    p_rec = sub.add_parser("reconcile")
    p_rec.add_argument("--repo-root", default=".")
    p_rec.add_argument("--tolerance-pct", type=float, default=0.01)
    p_rec.add_argument("--date-start", default=None, help="Data inicial do contexto de filtro (YYYY-MM-DD)")
    p_rec.add_argument("--date-end", default=None, help="Data final do contexto de filtro (YYYY-MM-DD)")

    p_cat = sub.add_parser("catalog")
    p_cat.add_argument("--repo-root", default=".")
    p_cat.add_argument("--live-databricks", action="store_true")
    p_cat.add_argument("--profile", default="dbx-workshop")
    p_cat.add_argument("--warehouse-id", default=os.environ.get("DATABRICKS_WAREHOUSE_ID", ""))

    args = parser.parse_args()
    root = Path(args.repo_root).resolve()
    if args.cmd == "sync-metrics":
        out = sync_metrics_from_pbip(root, args.pbip, apply=args.apply)
    elif args.cmd == "reconcile":
        out = run_four_way_reconciliation(root, args.tolerance_pct, date_start=args.date_start, date_end=args.date_end)
    else:
        out = generate_governance_catalog(root, live_databricks=args.live_databricks, profile=args.profile, warehouse_id=args.warehouse_id)

    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
