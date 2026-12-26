#!/usr/bin/env python3
"""Validador Determinístico de Paridade Numérica: Power BI (DAX) vs Unity Catalog Metric View (YAML 1.1).

1. Extrai o bloco YAML 1.1 real de `orders_executive.metric_view.sql` e valida sintaxe/medidas obrigatórias.
2. Verifica 100% de cobertura das 6 medidas DAX definidas em `bi/orders_executive/`.
3. Avalia as expressões REAIS extraídas do TMDL (via `_eval_dax_measure`) e da Metric View YAML
   (via `_eval_uc_measure`, incluindo validação da especificação `window`) em múltiplas fatias,
   comprovando divergência <= 0.01% e detectando qualquer mutação em DAX, SQL ou janela.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

REFERENCE_GOLD_ROWS = [
    {"order_date": "2026-01-15", "order_year": 2026, "country_code": "BR", "completed_orders": 640, "gross_revenue": 248000.0, "net_revenue": 223200.0},
    {"order_date": "2026-02-18", "order_year": 2026, "country_code": "BR", "completed_orders": 780, "gross_revenue": 292000.0, "net_revenue": 262800.0},
    {"order_date": "2026-01-20", "order_year": 2026, "country_code": "US", "completed_orders": 470, "gross_revenue": 202000.0, "net_revenue": 183820.0},
    {"order_date": "2026-02-22", "order_year": 2026, "country_code": "US", "completed_orders": 510, "gross_revenue": 218000.0, "net_revenue": 198380.0},
    {"order_date": "2026-02-10", "order_year": 2026, "country_code": "MX", "completed_orders": 510, "gross_revenue": 190000.0, "net_revenue": 169100.0},
    {"order_date": "2025-11-12", "order_year": 2025, "country_code": "BR", "completed_orders": 1180, "gross_revenue": 430000.0, "net_revenue": 382700.0},
    {"order_date": "2025-12-05", "order_year": 2025, "country_code": "US", "completed_orders": 810, "gross_revenue": 340000.0, "net_revenue": 306000.0},
]


def _load_script_module(script_path: Path, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Não foi possível carregar módulo auxiliar: {script_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _resolve_script(repo_root: Path, filename: str) -> Path:
    cand = repo_root / "scripts" / filename
    if cand.exists():
        return cand
    return Path(__file__).resolve().parents[3] / "scripts" / filename


def parse_metric_view_yaml(sql_path: Path) -> dict[str, Any]:
    raw = sql_path.read_text(encoding="utf-8")
    m = re.search(r"AS\s+\$\$(.*?)\$\$", raw, re.DOTALL)
    if not m:
        raise ValueError(f"Bloco YAML 'AS $$ ... $$' não encontrado em {sql_path}")
    parsed = yaml.safe_load(m.group(1))
    if not isinstance(parsed, dict) or str(parsed.get("version")) != "1.1":
        raise ValueError("Unity Catalog Metric View deve declarar version: 1.1")
    return parsed


def run_parity_check(repo_root: Path, tolerance_pct: float = 0.01) -> dict[str, Any]:
    sql_path = repo_root / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql"
    mv = parse_metric_view_yaml(sql_path)
    uc_measure_defs: dict[str, dict[str, Any]] = {m["name"]: m for m in mv.get("measures", [])}
    mv_measures = {k: str(v.get("expr", "")) for k, v in uc_measure_defs.items()}

    # Extrai medidas DAX reais do PBIP de referência
    tmdl_dir = repo_root / "bi" / "orders_executive" / "OrdersExecutive.SemanticModel" / "definition"
    extractor = repo_root / ".agents" / "skills" / "powerbi-reverse-engineer" / "scripts" / "extract_model_semantics.py"
    proc = subprocess.run([sys.executable, str(extractor), str(tmdl_dir)], capture_output=True, text=True, check=True)
    raw_pbi = json.loads(proc.stdout).get("measures", [])
    pbi_measures = {m["name"]: str(m["expression"]) for m in raw_pbi}
    pbi_measure_defs = {m["name"]: {"name": m["name"], "expression": str(m["expression"])} for m in raw_pbi}

    missing_in_uc = sorted(set(pbi_measures.keys()) - set(mv_measures.keys()))

    pbi_reg = _load_script_module(_resolve_script(repo_root, "pbi-regression.py"), "pbi_regression_parity")
    bi_rec = _load_script_module(_resolve_script(repo_root, "bi-e2e-reconciliation.py"), "bi_e2e_rec_parity")

    slices = [
        ("COUNTRY=BR", [r for r in REFERENCE_GOLD_ROWS if r["country_code"] == "BR"]),
        ("COUNTRY=US", [r for r in REFERENCE_GOLD_ROWS if r["country_code"] == "US"]),
        ("COUNTRY=MX", [r for r in REFERENCE_GOLD_ROWS if r["country_code"] == "MX"]),
        ("BR_YEAR=2026", [r for r in REFERENCE_GOLD_ROWS if r["country_code"] == "BR" and r["order_year"] == 2026]),
        ("US_YEAR=2026", [r for r in REFERENCE_GOLD_ROWS if r["country_code"] == "US" and r["order_year"] == 2026]),
    ]

    comparisons = []
    eval_errors: list[str] = []
    max_diff_pct = 0.0

    # B3 guard: em slice multi-moeda (ALL), medidas monetárias nativas no DAX devem retornar BLANK (None)
    for blocked_m in ("Gross Revenue", "Net Revenue"):
        if blocked_m in pbi_measure_defs:
            multi_val = pbi_reg._eval_dax_measure(blocked_m, pbi_measure_defs, REFERENCE_GOLD_ROWS)
            if multi_val is not None:
                eval_errors.append(f"ALL::{blocked_m}: DAX somou moedas distintas sem bloqueio ({multi_val})")

    for label, subset in slices:
        for mname in sorted(pbi_measures.keys()):
            if mname not in uc_measure_defs:
                continue
            try:
                dv_raw = pbi_reg._eval_dax_measure(mname, pbi_measure_defs, subset)
                if dv_raw is None:
                    eval_errors.append(f"{label}::{mname}: DAX retornou BLANK em slice de moeda única")
                    continue
                dv = float(dv_raw)
                uv = float(bi_rec._eval_uc_measure(mname, uc_measure_defs, subset))
            except Exception as exc:  # noqa: BLE001
                eval_errors.append(f"{label}::{mname}: {exc}")
                continue
            denom = abs(dv) if abs(dv) > 1e-9 else 1.0
            diff_pct = abs(dv - uv) / denom * 100.0
            max_diff_pct = max(max_diff_pct, diff_pct)
            comparisons.append({
                "slice": label,
                "measure": mname,
                "dax_value": dv,
                "uc_metric_view_value": uv,
                "diff_pct": round(diff_pct, 6),
                "within_tolerance": diff_pct <= tolerance_pct,
            })

    passed = (len(missing_in_uc) == 0) and (len(eval_errors) == 0) and (max_diff_pct <= tolerance_pct)
    return {
        "passed": passed,
        "metric_view_version": mv.get("version"),
        "pbi_measures_count": len(pbi_measures),
        "uc_measures_count": len(mv_measures),
        "missing_in_uc": missing_in_uc,
        "eval_errors": eval_errors,
        "slices_tested": len(slices),
        "comparisons_count": len(comparisons),
        "max_diff_pct": round(max_diff_pct, 6),
        "tolerance_pct": tolerance_pct,
        "lineage": [
            {"measure": k, "pbi_dax": pbi_measures[k], "uc_sql": mv_measures.get(k, "")}
            for k in sorted(pbi_measures.keys())
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Paridade Numérica Power BI DAX vs Unity Catalog Metric View")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--tolerance-pct", type=float, default=0.01)
    args = parser.parse_args()
    res = run_parity_check(Path(args.repo_root).resolve(), args.tolerance_pct)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
