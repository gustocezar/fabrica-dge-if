#!/usr/bin/env python3
"""Headless Read-Only Power BI DAX Homologator (Windows Local SSAS / Fabric XMLA / JSON Parity).

Resolve dois problemas reais de ambientes corporativos Windows:
  1. ZERO automação de GUI / Editor DAX do Power BI Desktop (nunca bloqueado por UIA/EDR/AppLocker).
  2. EXIGE Paridade de Contexto de Filtros (ex.: date_start=2026-01-01, date_end=2026-11-11):
     se origem e destino estiverem sob períodos diferentes, BLOQUEIA imediatamente com FILTER_CONTEXT_MISMATCH.

Subcomandos:
  - generate-probe : Gera query DAX EVALUATE somente-leitura + script PowerShell Windows (porta local msmdsrv)
                     + comando REST API Fabric/XMLA para coletar os números oficiais do motor VertiPaq.
  - query-xmla     : Executa query DAX somente-leitura via Power BI REST API (executeQueries) usando
                     PBI_DATASET_ID + PBI_ACCESS_TOKEN (variáveis de ambiente, sem hardcoded).
  - compare        : Compara origin.json (Power BI oficial) vs target.json (Databricks/React/HTML)
                     com trava estrita de Filter Context Parity + tolerância numérica (<= 0.01%).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from databricks_factory.powerbi.homologation_taxonomy import (
    HomologationInput,
    build_coverage_matrix,
)


def _parse_date_tuple(iso_date: str) -> tuple[int, int, int]:
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", iso_date.strip())
    if not m:
        raise ValueError(f"Data inválida (esperado YYYY-MM-DD): {iso_date}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def build_dax_evaluate_query(
    measures: list[str],
    date_table: str = "gold_orders_daily",
    date_column: str = "order_date",
    group_by_column: str | None = "country_code",
    date_start: str | None = None,
    date_end: str | None = None,
) -> str:
    """Gera query DAX EVALUATE 100% somente-leitura com filtro explícito de período."""
    filters: list[str] = []
    if date_start:
        y, m, d = _parse_date_tuple(date_start)
        filters.append(f"'{date_table}'[{date_column}] >= DATE({y}, {m}, {d})")
    if date_end:
        y, m, d = _parse_date_tuple(date_end)
        filters.append(f"'{date_table}'[{date_column}] <= DATE({y}, {m}, {d})")

    filter_expr = ""
    if filters:
        cond = " && ".join(filters)
        filter_expr = f"    FILTER(ALL('{date_table}'[{date_column}]), {cond}),\n"

    meas_lines = ",\n".join(f'    "{m}", [{m}]' for m in measures)
    group_line = f"    '{date_table}'[{group_by_column}],\n" if group_by_column else ""
    return f"EVALUATE\nSUMMARIZECOLUMNS(\n{group_line}{filter_expr}{meas_lines}\n)"


def generate_windows_ssas_probe(
    measures: list[str],
    date_table: str = "gold_orders_daily",
    date_column: str = "order_date",
    group_by_column: str | None = "country_code",
    date_start: str | None = "2026-01-01",
    date_end: str | None = "2026-11-11",
) -> dict[str, Any]:
    """Gera query DAX + PowerShell 100% read-only para coletar ground truth no Windows sem abrir Editor DAX."""
    dax = build_dax_evaluate_query(measures, date_table, date_column, group_by_column, date_start, date_end)
    ps_script = f"""# PowerShell Read-Only SSAS Local Probe (Windows Corporate Safe — ZERO GUI / ZERO Editor DAX)
# Pré-requisito: apenas deixe o .pbix/.pbip aberto no Power BI Desktop (somente leitura na porta local SSAS)
$wsRoot = Join-Path $env:LOCALAPPDATA "Microsoft\\Power BI Desktop\\AnalysisServicesWorkspaces"
$portFile = Get-ChildItem -Path $wsRoot -Filter "msmdsrv.port.txt" -Recurse -ErrorAction Stop | Sort-Object LastWriteTime -Descending | Select-Object -First 1
$port = [System.Text.Encoding]::Unicode.GetString([System.IO.File]::ReadAllBytes($portFile.FullName)).Trim()
Write-Host "Conectando somente-leitura em localhost:$port ..."

$dax = @"
{dax}
"@

$connStr = "Provider=MSOLAP;Data Source=localhost:$port;"
$conn = New-Object System.Data.OleDb.OleDbConnection($connStr)
$conn.Open()
$cmd = $conn.CreateCommand()
$cmd.CommandText = $dax
$reader = $cmd.ExecuteReader()
$rows = @()
while ($reader.Read()) {{
    $obj = [ordered]@{{}}
    for ($i = 0; $i -lt $reader.FieldCount; $i++) {{
        $obj[$reader.GetName($i)] = $reader.GetValue($i)
    }}
    $rows += $obj
}}
$conn.Close()
$payload = [ordered]@{{
    source = "powerbi-local-ssas-readonly"
    filter_context = [ordered]@{{ date_start = "{date_start or 'ALL'}"; date_end = "{date_end or 'ALL'}" }}
    rows = $rows
}}
$payload | ConvertTo-Json -Depth 6 | Set-Content -Encoding UTF8 "pbi_origin_ground_truth.json"
Write-Host "OK! Ground truth salvo em pbi_origin_ground_truth.json ($($rows.Count) linhas)."
"""
    return {
        "ok": True,
        "mode": "read-only-headless-probe",
        "filter_context": {"date_start": date_start or "ALL", "date_end": date_end or "ALL"},
        "dax_query": dax,
        "windows_powershell_script": ps_script,
        "fabric_rest_endpoint": "POST https://api.powerbi.com/v1.0/myorg/datasets/{PBI_DATASET_ID}/executeQueries",
        "fabric_rest_body": {"queries": [{"query": dax}], "serializerSettings": {"includeNulls": True}},
        "next_step": "python scripts/pbi-dax-homologator.py compare --origin pbi_origin_ground_truth.json --target target_values.json",
    }


def query_xmla_rest(dax_query: str, dataset_id: str, token: str, date_start: str | None = None, date_end: str | None = None) -> dict[str, Any]:
    """Executa query DAX somente-leitura via Power BI Service REST API (executeQueries)."""
    url = f"https://api.powerbi.com/v1.0/myorg/datasets/{dataset_id}/executeQueries"
    body = json.dumps({"queries": [{"query": dax_query}], "serializerSettings": {"includeNulls": True}}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    tables = data.get("results", [{}])[0].get("tables", [{}])
    rows = tables[0].get("rows", []) if tables else []
    return {
        "ok": True,
        "source": "powerbi-service-rest-xmla-readonly",
        "dataset_id": dataset_id,
        "filter_context": {"date_start": date_start or "ALL", "date_end": date_end or "ALL"},
        "rows_count": len(rows),
        "rows": rows,
    }


def _extract_metric_map(payload: dict[str, Any]) -> dict[str, float]:
    metrics: dict[str, float] = {}
    if "metrics" in payload:
        return {str(k): float(v) for k, v in payload["metrics"].items()}
    for idx, row in enumerate(payload.get("rows", [])):
        for k, v in row.items():
            if isinstance(v, (int, float)):
                metrics[f"row{idx}.{k.strip('[]')}"] = float(v)
    return metrics


def compare_origin_and_target(origin: dict[str, Any], target: dict[str, Any], tolerance_pct: float = 0.01) -> dict[str, Any]:
    """Compara ground truth do Power BI contra Databricks/React/HTML exigindo Filter Context Parity estrita."""
    orig_fc = origin.get("filter_context") or {}
    tgt_fc = target.get("filter_context") or {}

    o_start, o_end = str(orig_fc.get("date_start") or "ALL"), str(orig_fc.get("date_end") or "ALL")
    t_start, t_end = str(tgt_fc.get("date_start") or "ALL"), str(tgt_fc.get("date_end") or "ALL")

    orig_metrics = _extract_metric_map(origin)
    tgt_metrics = _extract_metric_map(target)

    if (o_start != t_start) or (o_end != t_end):
        mismatch_inputs = [
            HomologationInput(
                page="homologation",
                visual_id="dax_probe",
                measure=k,
                translation_status="translated",
                executed_rows_persisted=k in tgt_metrics,
                target_value=tgt_metrics.get(k),
                desktop_reference_value=ov,
                filter_context_equivalent=False,
                lineage_all_confirmed=True,
                tolerance_pct=tolerance_pct,
            )
            for k, ov in sorted(orig_metrics.items())
        ]
        return {
            "ok": False,
            "error_code": "FILTER_CONTEXT_MISMATCH",
            "message": (
                f"Bloqueado antes da comparação numérica: Power BI original usa período ({o_start} a {o_end}), "
                f"mas o destino usa ({t_start} a {t_end}). Alinhe o contexto de datas e reexecute."
            ),
            "origin_filter_context": {"date_start": o_start, "date_end": o_end},
            "target_filter_context": {"date_start": t_start, "date_end": t_end},
            "taxonomy_matrix": build_coverage_matrix(mismatch_inputs),
        }

    discrepancies: list[dict[str, Any]] = []
    taxonomy_inputs: list[HomologationInput] = []
    comparisons = 0
    max_diff_pct = 0.0
    for k, ov in sorted(orig_metrics.items()):
        if k not in tgt_metrics:
            discrepancies.append({"metric": k, "reason": "MISSING_IN_TARGET", "origin": ov, "target": None})
            taxonomy_inputs.append(
                HomologationInput(
                    page="homologation",
                    visual_id="dax_probe",
                    measure=k,
                    translation_status="translated",
                    executed_rows_persisted=False,
                    target_value=None,
                    desktop_reference_value=ov,
                    filter_context_equivalent=True,
                    lineage_all_confirmed=True,
                    tolerance_pct=tolerance_pct,
                )
            )
            continue
        tv = tgt_metrics[k]
        diff = 0.0 if abs(ov - tv) <= 1e-6 else round(abs(ov - tv) / max(abs(ov), 1e-9) * 100.0, 6)
        comparisons += 1
        max_diff_pct = max(max_diff_pct, diff)
        if diff > tolerance_pct:
            discrepancies.append({"metric": k, "origin": ov, "target": tv, "diff_pct": diff})
        taxonomy_inputs.append(
            HomologationInput(
                page="homologation",
                visual_id="dax_probe",
                measure=k,
                translation_status="translated",
                executed_rows_persisted=True,
                target_value=tv,
                desktop_reference_value=ov,
                filter_context_equivalent=True,
                lineage_all_confirmed=True,
                tolerance_pct=tolerance_pct,
            )
        )

    return {
        "ok": len(discrepancies) == 0 and comparisons > 0,
        "filter_context_matched": True,
        "filter_context": {"date_start": o_start, "date_end": o_end},
        "comparisons_count": comparisons,
        "max_diff_pct": max_diff_pct,
        "tolerance_pct": tolerance_pct,
        "discrepancies": discrepancies,
        "taxonomy_matrix": build_coverage_matrix(taxonomy_inputs),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Headless Read-Only Power BI DAX Homologator (Windows SSAS / Fabric XMLA)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_pr = sub.add_parser("generate-probe")
    p_pr.add_argument("--measures", default="Net Revenue,Gross Revenue,Completed Orders,Net Margin %")
    p_pr.add_argument("--date-table", default="gold_orders_daily")
    p_pr.add_argument("--date-column", default="order_date")
    p_pr.add_argument("--group-by", default="country_code")
    p_pr.add_argument("--date-start", default="2026-01-01")
    p_pr.add_argument("--date-end", default="2026-11-11")
    p_pr.add_argument("--out-ps1", default=None)

    p_xm = sub.add_parser("query-xmla")
    p_xm.add_argument("--dataset-id", default=os.environ.get("PBI_DATASET_ID", ""))
    p_xm.add_argument("--measures", default="Net Revenue,Gross Revenue,Completed Orders,Net Margin %")
    p_xm.add_argument("--date-table", default="gold_orders_daily")
    p_xm.add_argument("--date-column", default="order_date")
    p_xm.add_argument("--date-start", default="2026-01-01")
    p_xm.add_argument("--date-end", default="2026-11-11")
    p_xm.add_argument("--out-json", default=None)

    p_cmp = sub.add_parser("compare")
    p_cmp.add_argument("--origin", required=True)
    p_cmp.add_argument("--target", required=True)
    p_cmp.add_argument("--tolerance-pct", type=float, default=0.01)

    args = parser.parse_args()
    if args.cmd == "generate-probe":
        measures = [m.strip() for m in args.measures.split(",") if m.strip()]
        out = generate_windows_ssas_probe(
            measures=measures,
            date_table=args.date_table,
            date_column=args.date_column,
            group_by_column=args.group_by or None,
            date_start=args.date_start or None,
            date_end=args.date_end or None,
        )
        if args.out_ps1:
            Path(args.out_ps1).write_text(out["windows_powershell_script"], encoding="utf-8")
            out["written_ps1"] = args.out_ps1
    elif args.cmd == "query-xmla":
        token = os.environ.get("PBI_ACCESS_TOKEN", "")
        if not args.dataset_id or not token:
            out = {"ok": False, "error": "Configure PBI_DATASET_ID e PBI_ACCESS_TOKEN (variável de ambiente) para consulta XMLA/REST."}
        else:
            measures = [m.strip() for m in args.measures.split(",") if m.strip()]
            dax = build_dax_evaluate_query(measures, args.date_table, args.date_column, "country_code", args.date_start, args.date_end)
            out = query_xmla_rest(dax, args.dataset_id, token, args.date_start, args.date_end)
            if args.out_json:
                Path(args.out_json).write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        origin = json.loads(Path(args.origin).read_text(encoding="utf-8"))
        target = json.loads(Path(args.target).read_text(encoding="utf-8"))
        out = compare_origin_and_target(origin, target, args.tolerance_pct)

    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
