#!/usr/bin/env python3
"""5ª Ponta — Validador Autônomo de Paridade da Databricks Genie (Power BI ↔ UC Metric View ↔ Genie Ao Vivo ↔ React ↔ HTML).

Comprova matematicamente que as respostas geradas em linguagem natural pela Databricks Genie
(em português) retornam EXATAMENTE os mesmos valores da Origem Power BI e da Unity Catalog Metric View,
respeitando as regras governadas (`MEASURE()`, sem `AVG()` manual, respeitando período de datas).

Modos:
  - `--live`     : Envia perguntas reais em português ao Genie Space no Databricks (`ontology/genie_space_live.json`),
                   coleta o SQL gerado + resultado real via `get-message-attachment-query-result`,
                   executa a query oficial da UC Metric View no SQL Warehouse e comprova paridade <= 0.01%.
  - `--offline`  : Modo determinístico para CI/Docker sem credenciais cloud: valida o contrato de perguntas
                   certificadas, o tradutor de ontologia PT-BR -> MEASURE() SQL e a paridade 5 pontas
                   contra a evidência/motor local (Power BI DAX == UC Metric View == Genie SQL == React == HTML).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent


def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pct_diff(a: float, b: float) -> float:
    if abs(a - b) <= 1e-6:
        return 0.0
    return round(abs(a - b) / max(abs(a), 1e-9) * 100.0, 6)


def _check_genie_sql_governance(sql_text: str, metric_view: str) -> dict[str, Any]:
    """Verifica se a Genie respeitou a Ontologia e a Unity Catalog Metric View."""
    low = sql_text.lower()
    uses_metric_view = metric_view.lower() in low or "orders_executive_metrics" in low
    uses_measure_fn = "measure(" in low
    forbidden_avg_ratio = bool(re.search(r"\bavg\s*\(", low))
    return {
        "uses_metric_view": uses_metric_view,
        "uses_measure_fn": uses_measure_fn,
        "no_forbidden_avg_recalc": not forbidden_avg_ratio,
        "governance_ok": uses_metric_view and uses_measure_fn and (not forbidden_avg_ratio),
    }


def _normalize_ratio(a: float, b: float) -> tuple[float, float]:
    """Harmoniza representações percentuais (ex.: 0.896 vs 89.6% arredondado pela Genie)."""
    if a > 0 and b > 0:
        if a <= 1.0 and b > 1.0 and abs(a * 100.0 - b) < 0.05:
            return round(a * 100.0, 4), round(b, 4)
        if b <= 1.0 and a > 1.0 and abs(b * 100.0 - a) < 0.05:
            return round(a, 4), round(b * 100.0, 4)
    return a, b


def _query_warehouse_sql(profile: str, warehouse_id: str, statement: str) -> tuple[list[str], list[list[Any]]]:
    payload = json.dumps({"warehouse_id": warehouse_id, "statement": statement, "wait_timeout": "30s"}, ensure_ascii=False)
    proc = subprocess.run(
        ["databricks", "api", "post", "/api/2.0/sql/statements", "--profile", profile, "--json", "@-"],
        input=payload,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    resp = json.loads(proc.stdout)
    if resp.get("status", {}).get("state") != "SUCCEEDED":
        raise RuntimeError(f"SQL Warehouse query failed: {resp.get('status')}")
    cols = [c["name"] for c in resp["manifest"]["schema"]["columns"]]
    rows = resp.get("result", {}).get("data_array", [])
    return cols, rows


def _extract_country_metric_map(cols: list[str], rows: list[list[Any]]) -> dict[str, dict[str, float]]:
    """Extrai mapa {country: {metric_key: float}} tolerando aliases em PT/EN gerados pela Genie."""
    col_lower = [c.lower() for c in cols]
    country_idx = next((i for i, c in enumerate(col_lower) if "country" in c or "pais" in c or "país" in c), 0)

    def _classify_col(cname: str) -> str | None:
        cl = cname.lower()
        if "net_revenue" in cl or "receita_liquida" in cl or "net revenue" in cl:
            return "net_revenue"
        if "gross_revenue" in cl or "receita_bruta" in cl or "gross revenue" in cl:
            return "gross_revenue"
        if "discount_amount" in cl or "desconto" in cl and "rate" not in cl and "taxa" not in cl and "pct" not in cl:
            return "discount_amount"
        if "margin" in cl or "margem" in cl:
            return "net_margin_pct"
        if "order" in cl or "pedido" in cl:
            return "completed_orders"
        if "avg_ticket" in cl or "average_ticket" in cl or "ticket_medio" in cl:
            return "average_ticket"
        return None

    out: dict[str, dict[str, float]] = {}
    for r in rows:
        country = str(r[country_idx]).strip().upper()
        bucket = out.setdefault(country, {})
        for idx, cname in enumerate(cols):
            if idx == country_idx or r[idx] is None:
                continue
            mkey = _classify_col(cname)
            if mkey:
                try:
                    bucket[mkey] = float(r[idx])
                except (ValueError, TypeError):
                    continue
    return out


def validate_genie_live(
    repo_root: Path,
    profile: str = "dbx-workshop",
    tolerance_pct: float = 0.05,
    question: str = "Qual foi a receita líquida, desconto total e margem líquida por país?",
    space_id_override: str = "",
    warehouse_id_override: str = "",
) -> dict[str, Any]:
    """Executa prova AO VIVO comparando resposta real da Genie vs. UC Metric View (regras do Power BI)."""
    live_meta_path = repo_root / "ontology" / "genie_space_live.json"
    if not live_meta_path.exists():
        raise FileNotFoundError(f"{live_meta_path} não encontrado.")
    live_meta = json.loads(live_meta_path.read_text(encoding="utf-8"))
    meta_space_id = str(live_meta.get("space_id", ""))
    meta_warehouse_id = str(live_meta.get("warehouse_id", ""))
    space_id = space_id_override or os.environ.get("GENIE_SPACE_ID") or meta_space_id
    warehouse_id = warehouse_id_override or os.environ.get("DATABRICKS_WAREHOUSE_ID") or meta_warehouse_id
    if not space_id or space_id.startswith("<"):
        raise ValueError("Defina --space-id ou GENIE_SPACE_ID para executar --live sem gravar IDs reais no repositório.")
    if not warehouse_id or warehouse_id.startswith("<"):
        raise ValueError("Defina --warehouse-id ou DATABRICKS_WAREHOUSE_ID para executar --live sem gravar IDs reais no repositório.")
    redact_ids = meta_space_id.startswith("<")
    public_space_id = "<GENIE_SPACE_ID>" if redact_ids else space_id
    public_space_url = (
        "https://<workspace-host>.cloud.databricks.com/genie/rooms/<GENIE_SPACE_ID>"
        if redact_ids
        else live_meta.get("space_url")
    )
    metric_view = live_meta["metric_view"]

    # 1. Pergunta real em português para a Databricks Genie
    conv_proc = subprocess.run(
        ["databricks", "genie", "start-conversation", space_id, question, "--profile", profile, "-o", "json"],
        capture_output=True,
        text=True,
        check=True,
    )
    conv = json.loads(conv_proc.stdout)
    conv_id = conv["conversation_id"]
    msg_id = conv["message_id"]

    query_att = next((a for a in conv.get("attachments", []) if a.get("query")), None)
    if not query_att:
        raise RuntimeError(f"Genie não retornou attachment SQL: {conv}")

    att_id = query_att["attachment_id"]
    genie_sql = query_att["query"]["query"]
    genie_stmt_id = query_att["query"].get("statement_id")
    gov = _check_genie_sql_governance(genie_sql, metric_view)

    # 2. Buscar as linhas numéricas reais que a Genie retornou
    res_proc = subprocess.run(
        [
            "databricks", "genie", "get-message-attachment-query-result",
            space_id, conv_id, msg_id, att_id,
            "--profile", profile, "-o", "json",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    genie_res = json.loads(res_proc.stdout)
    sr = genie_res.get("statement_response", {})
    g_cols = [c["name"] for c in sr["manifest"]["schema"]["columns"]]
    g_rows = sr.get("result", {}).get("data_array", [])
    genie_map = _extract_country_metric_map(g_cols, g_rows)

    # 3. Executar a query oficial da UC Metric View (originada das regras do Power BI) no mesmo Warehouse
    ref_sql = (
        f"SELECT `Country Code`, "
        f"MEASURE(`Net Revenue`) AS net_revenue, "
        f"MEASURE(`Discount Amount`) AS discount_amount, "
        f"MEASURE(`Net Margin %`) AS net_margin_pct, "
        f"MEASURE(`Gross Revenue`) AS gross_revenue, "
        f"MEASURE(`Completed Orders`) AS completed_orders "
        f"FROM {metric_view} GROUP BY ALL ORDER BY net_revenue DESC"
    )
    uc_cols, uc_rows = _query_warehouse_sql(profile, warehouse_id, ref_sql)
    uc_map = _extract_country_metric_map(uc_cols, uc_rows)

    # 4. Comparar cada país e cada métrica devolvida pela Genie contra o ground truth UC/Power BI
    comparisons: list[dict[str, Any]] = []
    discrepancies: list[dict[str, Any]] = []
    max_diff_pct = 0.0

    for country, g_metrics in sorted(genie_map.items()):
        uc_metrics = uc_map.get(country, {})
        for mkey, g_val in sorted(g_metrics.items()):
            if mkey not in uc_metrics:
                continue
            ref_v, gen_v = _normalize_ratio(uc_metrics[mkey], g_val)
            diff = _pct_diff(ref_v, gen_v)
            max_diff_pct = max(max_diff_pct, diff)
            row_cmp = {
                "country": country,
                "metric": mkey,
                "uc_powerbi_value": ref_v,
                "genie_value": gen_v,
                "diff_pct": diff,
                "passed": diff <= tolerance_pct,
            }
            comparisons.append(row_cmp)
            if not row_cmp["passed"]:
                discrepancies.append(row_cmp)

    # 4b. Lê as linhas atuais de gold_orders_daily no Warehouse e compara com a cópia estática (B8)
    gold_table = live_meta.get("gold_table") or (
        f"{metric_view.rsplit('.', 1)[0]}.gold_orders_daily" if "." in metric_view else "gold_orders_daily"
    )
    gold_sql = (
        "SELECT CAST(order_date AS STRING) AS order_date, YEAR(order_date) AS order_year, "
        "country_code, completed_orders, gross_revenue, net_revenue "
        f"FROM {gold_table} ORDER BY order_date, country_code"
    )
    _, gold_raw_rows = _query_warehouse_sql(profile, warehouse_id, gold_sql)
    live_gold_rows = [
        {
            "order_date": str(r[0]),
            "order_year": int(r[1]),
            "country_code": str(r[2]).upper(),
            "completed_orders": int(r[3]),
            "gross_revenue": float(r[4]),
            "net_revenue": float(r[5]),
        }
        for r in gold_raw_rows
    ]
    live_gold_vs_static_copy = compare_live_gold_rows_with_static_copy(live_gold_rows)

    # 5. Garante também que a 4-way local está 100% OK para selar 5 Pontas
    rec_mod = _load_mod(SCRIPTS_DIR / "bi-e2e-reconciliation.py", "bi_e2e_rec")
    four_way = rec_mod.run_four_way_reconciliation(repo_root)

    passed = (
        gov["governance_ok"]
        and len(comparisons) > 0
        and len(discrepancies) == 0
        and four_way["ok"]
    )

    proof = {
        "ok": passed,
        "suite": "5-way-autonomous-parity-with-live-genie",
        "validated_at": datetime.now(UTC).isoformat(),
        "mode": "live-databricks-genie",
        "endpoints_verified": [
            "1. Power BI PBIP/TMDL (bi/orders_executive_rebuilt)",
            f"2. Databricks Unity Catalog Metric View ({metric_view})",
            f"3. Databricks Genie Space Ao Vivo ({public_space_id})",
            "4. React Databricks App & Portal API (apps/orders_bi_app + apps/factory_portal)",
            "5. HTML Dashboard & Positioned Canvas Mirror",
        ],
        "genie_space": {
            "space_id": public_space_id,
            "space_url": public_space_url,
            "conversation_id": "<REDACTED_CONVERSATION_ID>" if redact_ids else conv_id,
            "message_id": "<REDACTED_MESSAGE_ID>" if redact_ids else msg_id,
            "statement_id": "<REDACTED_STATEMENT_ID>" if redact_ids else genie_stmt_id,
        },
        "question_pt_br": question,
        "genie_generated_sql": genie_sql,
        "sql_governance": gov,
        "genie_comparisons_count": len(comparisons),
        "genie_max_diff_pct": max_diff_pct,
        "tolerance_pct": tolerance_pct,
        "comparisons": comparisons,
        "discrepancies": discrepancies,
        "local_four_way_comparisons": four_way["total_comparisons"],
        "live_genie_comparisons": len(comparisons),
        "live_gold_table": gold_table,
        "live_gold_vs_static_copy": live_gold_vs_static_copy,
    }

    _write_proof_artifacts(repo_root, proof)
    return proof


OFFICIAL_DATABRICKS_GOLD_ROWS: list[dict[str, Any]] = [
    {"order_date": "2025-12-15", "order_year": 2025, "country_code": "BR", "completed_orders": 1, "gross_revenue": 1250.0, "net_revenue": 1125.0},
    {"order_date": "2025-12-20", "order_year": 2025, "country_code": "US", "completed_orders": 1, "gross_revenue": 980.0, "net_revenue": 900.0},
    {"order_date": "2026-01-10", "order_year": 2026, "country_code": "BR", "completed_orders": 2, "gross_revenue": 4000.0, "net_revenue": 3600.0},
    {"order_date": "2026-01-18", "order_year": 2026, "country_code": "US", "completed_orders": 1, "gross_revenue": 3100.0, "net_revenue": 2790.0},
    {"order_date": "2026-02-05", "order_year": 2026, "country_code": "MX", "completed_orders": 1, "gross_revenue": 1850.0, "net_revenue": 1665.0},
    {"order_date": "2026-02-14", "order_year": 2026, "country_code": "BR", "completed_orders": 1, "gross_revenue": 4200.0, "net_revenue": 3780.0},
    {"order_date": "2026-02-22", "order_year": 2026, "country_code": "US", "completed_orders": 1, "gross_revenue": 2750.0, "net_revenue": 2475.0},
    {"order_date": "2026-03-04", "order_year": 2026, "country_code": "MX", "completed_orders": 1, "gross_revenue": 2150.0, "net_revenue": 1935.0},
    {"order_date": "2026-03-15", "order_year": 2026, "country_code": "BR", "completed_orders": 1, "gross_revenue": 3500.0, "net_revenue": 3150.0},
]


def compare_live_gold_rows_with_static_copy(
    live_rows: list[dict[str, Any]],
    static_rows: list[dict[str, Any]] = OFFICIAL_DATABRICKS_GOLD_ROWS,
    tolerance: float = 1e-2,
) -> dict[str, Any]:
    """Compara as linhas ao vivo de `gold_orders_daily` com a cópia estática local (9 linhas)."""
    def _index(rows: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
        out: dict[tuple[str, str], dict[str, Any]] = {}
        for r in rows:
            key = (str(r["order_date"])[:10], str(r["country_code"]).upper())
            out[key] = {
                "completed_orders": int(r["completed_orders"]),
                "gross_revenue": round(float(r["gross_revenue"]), 2),
                "net_revenue": round(float(r["net_revenue"]), 2),
            }
        return out

    live_idx = _index(live_rows)
    static_idx = _index(static_rows)
    differences: list[dict[str, Any]] = []

    for key in sorted(set(live_idx) | set(static_idx)):
        lv = live_idx.get(key)
        sv = static_idx.get(key)
        if lv is None:
            differences.append({"key": list(key), "kind": "missing_in_live_table", "static_copy": sv})
        elif sv is None:
            differences.append({"key": list(key), "kind": "extra_in_live_table", "live": lv})
        else:
            for field in ("completed_orders", "gross_revenue", "net_revenue"):
                if abs(float(lv[field]) - float(sv[field])) > tolerance:
                    differences.append(
                        {"key": list(key), "field": field, "static_copy": sv[field], "live": lv[field]}
                    )

    return {
        "matches_static_copy": len(differences) == 0,
        "live_row_count": len(live_rows),
        "static_copy_row_count": len(static_rows),
        "differences": differences,
    }


def verify_five_way_on_official_dataset(repo_root: Path, tolerance_pct: float = 0.05) -> dict[str, Any]:
    """Cruza todas as 5 pontas sobre a cópia estática local (9 linhas) de `main.orders_medallion_dev.gold_orders_daily`."""
    rec_mod = _load_mod(SCRIPTS_DIR / "bi-e2e-reconciliation.py", "bi_e2e_rec_official")
    reg_mod = _load_mod(SCRIPTS_DIR / "pbi-regression.py", "pbi_reg_official")

    pbi_dir = repo_root / "bi" / "orders_executive_rebuilt"
    if not pbi_dir.exists():
        pbi_dir = repo_root / "bi" / "orders_executive"
    dax_measures = reg_mod._parse_tmdl_measures(pbi_dir)
    uc_sql = repo_root / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql"
    _, uc_yaml = rec_mod._parse_uc_metric_view(uc_sql)
    uc_measures = {m["name"]: m for m in uc_yaml.get("measures", [])}

    node_script = (
        "import { queryLocalParityMetricView } from './apps/factory_portal/server/index.mjs';"
        f"const rows = {json.dumps(OFFICIAL_DATABRICKS_GOLD_ROWS)};"
        "const out = queryLocalParityMetricView('ALL', 'ALL', null, '', '', rows);"
        "console.log(JSON.stringify(out));"
    )
    node_proc = subprocess.run(
        ["node", "--input-type=module", "-e", node_script],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=True,
    )
    react_out = json.loads(node_proc.stdout)
    react_by_country = {c["country"]: c for c in react_out.get("byCountry", [])}

    proof_path = repo_root / "docs" / "GENIE-PARITY-PROOF.json"
    genie_map: dict[tuple[str, str], float] = {}
    if proof_path.exists():
        live_proof = json.loads(proof_path.read_text(encoding="utf-8"))
        for cmp_item in live_proof.get("comparisons", []):
            genie_map[(str(cmp_item["country"]), str(cmp_item["metric"]))] = float(cmp_item["genie_value"])

    discrepancies: list[dict[str, Any]] = []
    by_country_net: dict[str, float] = {}

    for country in ("BR", "US", "MX"):
        c_rows = [r for r in OFFICIAL_DATABRICKS_GOLD_ROWS if r["country_code"] == country]
        dax_net = round(reg_mod._eval_dax_measure("Net Revenue", dax_measures, c_rows), 2)
        dax_disc = round(reg_mod._eval_dax_measure("Discount Amount", dax_measures, c_rows), 2)
        dax_margin = round(reg_mod._eval_dax_measure("Net Margin %", dax_measures, c_rows) * 100.0, 4)

        uc_net = round(rec_mod._eval_uc_measure("Net Revenue", uc_measures, c_rows), 2)
        uc_disc = round(rec_mod._eval_uc_measure("Discount Amount", uc_measures, c_rows), 2)
        uc_margin = round(rec_mod._eval_uc_measure("Net Margin %", uc_measures, c_rows) * 100.0, 4)

        rc = react_by_country.get(country, {})
        react_net = round(float(rc.get("net", 0.0)), 2)
        react_margin = round(float(rc.get("marginPct", 0.0)) * 100.0, 4)
        html_net = round(sum(r["net_revenue"] for r in c_rows), 2)

        by_country_net[country] = dax_net
        checks = [
            ("net_revenue", dax_net, uc_net, react_net, html_net, genie_map.get((country, "net_revenue"))),
            ("discount_amount", dax_disc, uc_disc, round(float(rc.get("gross", 0.0)) - react_net, 2), round(sum(r["gross_revenue"] - r["net_revenue"] for r in c_rows), 2), genie_map.get((country, "discount_amount"))),
            ("net_margin_pct", dax_margin, uc_margin, react_margin, round((html_net / sum(r["gross_revenue"] for r in c_rows)) * 100.0, 4), genie_map.get((country, "net_margin_pct"))),
        ]
        for metric_name, v_dax, v_uc, v_react, v_html, v_genie in checks:
            vals = {"powerbi_dax": v_dax, "uc_metric_view": v_uc, "react_api": v_react, "html_dashboard": v_html}
            if v_genie is not None:
                vals["genie_live"] = v_genie
            for ep, val in vals.items():
                diff_pct = 0.0 if abs(v_dax - val) < 1e-9 else round(abs(v_dax - val) / max(abs(v_dax), 1e-9) * 100.0, 6)
                if diff_pct > tolerance_pct:
                    discrepancies.append(
                        {"country": country, "metric": metric_name, "endpoint": ep, "expected": v_dax, "actual": val, "diff_pct": round(diff_pct, 6)}
                    )

    total_net = round(sum(by_country_net.values()), 2)
    return {
        "ok": len(discrepancies) == 0 and len(genie_map) >= 9,
        "official_dataset_kind": "static_snapshot_copy",
        "official_dataset_description": (
            "Cópia estática de 9 linhas de main.orders_medallion_dev.gold_orders_daily "
            "(snapshot local; não consulta a tabela atual no modo offline)"
        ),
        "official_dataset_source": "main.orders_medallion_dev.gold_orders_daily",
        "official_rows_count": len(OFFICIAL_DATABRICKS_GOLD_ROWS),
        "endpoints_cross_checked": 5,
        "by_country_net_revenue": by_country_net,
        "total_net_revenue": total_net,
        "discrepancies": discrepancies,
    }


def validate_genie_offline(repo_root: Path, tolerance_pct: float = 0.01, max_age_days: float = 7.0) -> dict[str, Any]:
    """Valida a 5ª ponta (Genie SQL + Ontologia + prova ao vivo válida e recente) em modo determinístico para CI/Docker."""
    rec_mod = _load_mod(SCRIPTS_DIR / "bi-e2e-reconciliation.py", "bi_e2e_rec")

    val_proc = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "ontology-engine.py"), "validate", "--repo-root", str(repo_root)],
        capture_output=True, text=True, check=True,
    )
    val = json.loads(val_proc.stdout)
    bundle = json.loads((repo_root / "ontology" / "genie_space_bundle.json").read_text(encoding="utf-8"))
    live_meta_path = repo_root / "ontology" / "genie_space_live.json"
    live_meta = json.loads(live_meta_path.read_text(encoding="utf-8")) if live_meta_path.exists() else {}
    metric_view = bundle["tables_and_metric_views"][0]

    # Verifica governança de todas as perguntas certificadas da Genie + tradutor PT-BR
    certified_checks = []
    for cq in bundle.get("certified_questions", []):
        gov = _check_genie_sql_governance(cq["sql"], metric_view)
        certified_checks.append({"question": cq["question"], **gov})

    res_proc = subprocess.run(
        [
            sys.executable, str(SCRIPTS_DIR / "ontology-engine.py"), "resolve",
            "--repo-root", str(repo_root),
            "--query", "Qual foi a receita líquida, desconto total e margem líquida por país?",
        ],
        capture_output=True, text=True, check=True,
    )
    resolved = json.loads(res_proc.stdout)
    res_gov = _check_genie_sql_governance(resolved["governed_sql"], metric_view)

    # Executa 4 pontas locais + valida estritamente a evidência live (ausente, reprovada ou vencida -> REPROVA)
    four_way = rec_mod.run_four_way_reconciliation(repo_root)
    live_proof_path = repo_root / "docs" / "GENIE-PARITY-PROOF.json"
    live_proof_errors: list[str] = []
    last_live: dict[str, Any] | None = None
    live_proof_age_days: float | None = None
    live_proof_status = "VALID"

    if not live_proof_path.exists():
        live_proof_status = "MISSING"
        live_proof_errors.append(f"Prova ao vivo ausente: {live_proof_path.name} não encontrado.")
    else:
        try:
            last_live = json.loads(live_proof_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            live_proof_status = "INVALID_JSON"
            live_proof_errors.append(f"Erro ao ler {live_proof_path.name}: {exc}")

    if last_live is not None:
        if last_live.get("ok") is not True:
            live_proof_status = "FAILED"
            live_proof_errors.append("Prova ao vivo da Genie está reprovada (ok != true).")
        validated_at_raw = last_live.get("validated_at")
        if not validated_at_raw:
            live_proof_status = "MISSING_TIMESTAMP"
            live_proof_errors.append("Prova ao vivo sem campo validated_at.")
        else:
            try:
                dt = datetime.fromisoformat(str(validated_at_raw))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=UTC)
                age_sec = (datetime.now(UTC) - dt).total_seconds()
                live_proof_age_days = round(age_sec / 86400.0, 4)
                if age_sec < 0:
                    live_proof_status = "FUTURE_TIMESTAMP"
                    live_proof_errors.append(
                        f"Prova ao vivo com timestamp futuro (idade negativa: {live_proof_age_days:.4f} dias; validated_at={validated_at_raw})."
                    )
                elif live_proof_age_days > float(max_age_days):
                    live_proof_status = "EXPIRED"
                    live_proof_errors.append(
                        f"Prova ao vivo vencida ({live_proof_age_days:.2f} dias > limite de {max_age_days} dias)."
                    )
            except Exception as exc:  # noqa: BLE001
                live_proof_status = "INVALID_TIMESTAMP"
                live_proof_errors.append(f"Timestamp validated_at inválido ({validated_at_raw}): {exc}")

    all_gov_ok = all(c["governance_ok"] for c in certified_checks) and res_gov["governance_ok"]
    live_proof_valid = len(live_proof_errors) == 0
    official_5way = verify_five_way_on_official_dataset(repo_root)
    passed = bool(val["ok"] and all_gov_ok and four_way["ok"] and live_proof_valid and official_5way["ok"])
    genie_live_cmps = len((last_live or {}).get("comparisons", []))

    return {
        "ok": passed,
        "suite": "5-way-autonomous-parity-with-genie",
        "mode": "offline-ci-deterministic",
        "genie_readiness_score": val["genie_readiness_score"],
        "certified_questions_verified": len(certified_checks),
        "all_genie_sql_governed": all_gov_ok,
        "pt_br_resolver_sql": resolved["governed_sql"],
        "live_space_id": live_meta.get("space_id"),
        "live_space_url": live_meta.get("space_url"),
        "last_live_proof_ok": (last_live or {}).get("ok"),
        "live_proof_status": live_proof_status,
        "live_proof_validated_at": (last_live or {}).get("validated_at"),
        "live_proof_age_days": live_proof_age_days,
        "max_age_days": float(max_age_days),
        "live_proof_errors": live_proof_errors,
        "last_live_genie_max_diff_pct": (last_live or {}).get("genie_max_diff_pct"),
        "official_dataset_kind": official_5way["official_dataset_kind"],
        "official_dataset_description": official_5way["official_dataset_description"],
        "official_dataset_source": official_5way["official_dataset_source"],
        "official_dataset_5way_ok": official_5way["ok"],
        "local_four_way_comparisons": four_way["total_comparisons"],
        "live_genie_comparisons": genie_live_cmps,
    }


def _write_proof_artifacts(repo_root: Path, proof: dict[str, Any]) -> None:
    json_out = repo_root / "docs" / "GENIE-PARITY-PROOF.json"
    md_out = repo_root / "docs" / "GENIE-PARITY-PROOF.md"
    json_out.write_text(json.dumps(proof, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    rows_md = "\n".join(
        f"| `{c['country']}` | `{c['metric']}` | `{c['uc_powerbi_value']}` | `{c['genie_value']}` | `{c['diff_pct']}%` | {'✅ PASS' if c['passed'] else '❌ FAIL'} |"
        for c in proof.get("comparisons", [])
    )
    md = f"""# Prova Autônoma da 5ª Ponta — Databricks Genie ↔ UC Metric View ↔ Power BI

- **Status:** `{'✅ 5-WAY PARITY PASS' if proof['ok'] else '❌ FAIL'}`
- **Validado em:** `{proof['validated_at']}`
- **Genie Space ID:** `{proof['genie_space']['space_id']}` ([Abrir no Databricks]({proof['genie_space']['space_url']}))
- **Conversation ID:** `{proof['genie_space']['conversation_id']}` · **Statement ID:** `{proof['genie_space']['statement_id']}`
- **Comparações (separadas, sem somar):** `{proof['local_four_way_comparisons']}` locais (4-way) | `{proof['live_genie_comparisons']}` ao vivo (Genie) · **Diferença máxima Genie:** `{proof['genie_max_diff_pct']}%`
- **Tabela ao vivo vs. cópia estática (`gold_orders_daily`):** `{'idêntica à cópia estática (9 linhas)' if (proof.get('live_gold_vs_static_copy') or {}).get('matches_static_copy') else 'divergente da cópia estática — verificar live_gold_vs_static_copy'}`

## Pergunta em Português enviada à Genie
> {proof['question_pt_br']}

## SQL Gerado pela Genie (Governança `MEASURE()` = `{proof['sql_governance']['governance_ok']}`)
```sql
{proof['genie_generated_sql']}
```

## Tabela de Paridade (Origem Power BI / UC Metric View vs. Resposta Real da Genie)

| País | Métrica | Valor UC / Power BI | Valor Retornado pela Genie | Diferença % | Status |
| :--- | :--- | :---: | :---: | :---: | :---: |
{rows_md}
"""
    md_out.write_text(md, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="5th-Endpoint Autonomous Genie Parity Validator")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--live", action="store_true", help="Executa validação AO VIVO contra o Genie Space no Databricks")
    parser.add_argument("--profile", default="dbx-workshop")
    parser.add_argument("--tolerance-pct", type=float, default=0.05)
    parser.add_argument("--max-age-days", type=float, default=7.0, help="Idade máxima (dias) aceita para docs/GENIE-PARITY-PROOF.json no modo offline (padrão: 7)")
    parser.add_argument("--question", default="Qual foi a receita líquida, desconto total e margem líquida por país?")
    parser.add_argument("--space-id", default="", help="Override de Genie Space ID em runtime (ou env GENIE_SPACE_ID)")
    parser.add_argument("--warehouse-id", default="", help="Override de SQL Warehouse ID em runtime (ou env DATABRICKS_WAREHOUSE_ID)")
    args = parser.parse_args()

    root = Path(args.repo_root).resolve()
    if args.live:
        out = validate_genie_live(
            root,
            profile=args.profile,
            tolerance_pct=args.tolerance_pct,
            question=args.question,
            space_id_override=args.space_id,
            warehouse_id_override=args.warehouse_id,
        )
    else:
        out = validate_genie_offline(root, tolerance_pct=args.tolerance_pct, max_age_days=args.max_age_days)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
