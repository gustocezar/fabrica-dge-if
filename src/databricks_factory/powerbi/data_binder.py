"""Validated Data Binder for Power BI Migration HTML & React Outputs (v6.1.0).

Binds real consulted Databricks query outputs (`dados.json` OR a
`scripts/dbx-sql-executor.py` run directory with `checkpoint.json` +
`results/*.json`) into:
  - `bound_dashboard.html` (4 selectable visual themes, DOM search/filter,
    multi-currency separation guard, honest execution banner);
  - `BoundDashboardData.ts` (typed React/TypeScript module with provenance);
  - `bind_report.json` (auditable bound vs. blocked breakdown).

STRICT SAFETY GUARDS:
  - Blocks any query with `status != "succeeded"` (`QUERY_FAILED`);
  - Blocks any query with `truncated == True` (`TRUNCATED_RESULT`);
  - Blocks any query containing `NaN`, `Infinity`, or `-Infinity`
    (`NON_FINITE_NUMERIC_VALUE`);
  - Never sums mixed currencies into a single combined total;
  - Never claims `HOMOLOGATED` without an external Power BI Desktop comparison.
"""

from __future__ import annotations

import html
import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_NON_FINITE_STRINGS = {"nan", "inf", "+inf", "-inf", "infinity", "+infinity", "-infinity"}
_CURRENCY_COLUMN_NAMES = {"currency", "currency_code", "moeda"}


def _is_non_finite_value(val: Any) -> bool:
    if isinstance(val, bool):
        return False
    if isinstance(val, float):
        return not math.isfinite(val)
    return isinstance(val, str) and val.strip().lower() in _NON_FINITE_STRINGS


def _load_queries_from_input(input_path: Path) -> list[dict[str, Any]]:
    if input_path.is_dir():
        cp_path = input_path / "checkpoint.json"
        if not cp_path.is_file():
            raise FileNotFoundError(f"checkpoint.json não encontrado em {input_path}")
        cp = json.loads(cp_path.read_text(encoding="utf-8"))
        results_dir = input_path / "results"
        loaded: list[dict[str, Any]] = []
        for qid, meta in (cp.get("queries") or {}).items():
            rec = dict(meta)
            rec.setdefault("query_id", qid)
            res_file = rec.get("result_file")
            if res_file and (results_dir / str(res_file)).is_file():
                payload = json.loads((results_dir / str(res_file)).read_text(encoding="utf-8"))
                rec.update(payload)
            loaded.append(rec)
        return loaded

    raw = json.loads(input_path.read_text(encoding="utf-8"))
    if isinstance(raw, dict) and isinstance(raw.get("queries"), list):
        return [dict(item) for item in raw["queries"]]
    if isinstance(raw, dict) and isinstance(raw.get("queries"), dict):
        return [{"query_id": k, **v} for k, v in raw["queries"].items()]
    if isinstance(raw, list):
        return [dict(item) for item in raw]
    if isinstance(raw, dict) and "rows" in raw:
        return [dict(raw)]
    return []


def _normalize_rows(columns: list[str], rows: list[Any]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for row in rows:
        if isinstance(row, dict):
            normalized.append(row)
        elif isinstance(row, list):
            normalized.append(
                {columns[idx] if idx < len(columns) else f"col_{idx}": val for idx, val in enumerate(row)}
            )
    return normalized


def _detect_currencies(columns: list[str], dict_rows: list[dict[str, Any]]) -> list[str]:
    ccy_cols = [c for c in columns if c.strip().lower() in _CURRENCY_COLUMN_NAMES]
    if not ccy_cols:
        return []
    found: set[str] = set()
    for row in dict_rows:
        for col in ccy_cols:
            v = str(row.get(col) or "").strip().upper()
            if v:
                found.add(v)
    return sorted(found)


def _render_bound_html(
    *,
    title: str,
    bound_datasets: list[dict[str, Any]],
    blocked_queries: list[dict[str, Any]],
    mixed_currencies: bool,
    currencies_detected: list[str],
    generated_at_utc: str,
) -> str:
    safe_title = html.escape(title)
    data_json_embedded = json.dumps(bound_datasets, ensure_ascii=False).replace("</", "<\\/")
    blocked_html = ""
    if blocked_queries:
        items = "".join(
            f"<li><strong>{html.escape(b['query_id'])}</strong> — "
            f"<code>{html.escape(b['reason_code'])}</code>: {html.escape(b['message'])}</li>"
            for b in blocked_queries
        )
        blocked_html = (
            '<section class="alert-block" role="alert">'
            "<h3>⚠ Visuais bloqueados por integridade de dados (nunca substituídos por 0,00)</h3>"
            f"<ul>{items}</ul></section>"
        )

    currency_banner = ""
    if mixed_currencies:
        ccy_list = ", ".join(html.escape(c) for c in currencies_detected)
        currency_banner = (
            '<div class="alert-warn" role="status">'
            f"<strong>Múltiplas moedas detectadas ({ccy_list}):</strong> "
            "a soma consolidada direta de moedas nativas está bloqueada; analise cada moeda separadamente "
            "ou use as medidas convertidas em BRL pela taxa histórica da data do pedido."
            "</div>"
        )

    return f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_title} — Dashboard Vinculado (v6.1.0)</title>
  <style>
    :root {{ --bg:#0b1120; --surface:#111c33; --border:#24344f; --text:#f1f5f9; --muted:#94a3b8; --accent:#22d3ee; }}
    body[data-theme="mirror"] {{ --bg:#f8fafc; --surface:#ffffff; --border:#cbd5e1; --text:#0f172a; --muted:#475569; --accent:#0284c7; }}
    body[data-theme="executive-clean"] {{ --bg:#f1f5f9; --surface:#ffffff; --border:#e2e8f0; --text:#1e293b; --muted:#64748b; --accent:#0f766e; }}
    body[data-theme="operational-drilldown"] {{ --bg:#0f172a; --surface:#1e293b; --border:#334155; --text:#f8fafc; --muted:#94a3b8; --accent:#f59e0b; }}
    body[data-theme="dark-databricks"] {{ --bg:#070b14; --surface:#0f172a; --border:#24324a; --text:#f1f5f9; --muted:#94a3b8; --accent:#22d3ee; }}
    body {{ margin:0; font-family:Inter,system-ui,sans-serif; background:var(--bg); color:var(--text); padding:24px; }}
    .wrap {{ max-width:1180px; margin:0 auto; }}
    .topbar {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; margin-bottom:16px; }}
    .theme-bar {{ display:flex; flex-wrap:wrap; gap:8px; }}
    .btn {{ border:1px solid var(--border); background:var(--surface); color:var(--text); padding:7px 12px; border-radius:999px; cursor:pointer; font-weight:700; font-size:12px; }}
    .btn.active {{ border-color:var(--accent); color:var(--accent); }}
    .banner-exec {{ background:rgba(34,211,238,0.12); border:1px solid var(--accent); border-radius:12px; padding:12px 16px; margin-bottom:16px; font-size:13px; }}
    .alert-block {{ background:rgba(244,63,94,0.14); border:1px solid #fb7185; border-radius:12px; padding:14px 16px; margin-bottom:16px; }}
    .alert-warn {{ background:rgba(251,191,36,0.14); border:1px solid #fbbf24; border-radius:12px; padding:12px 16px; margin-bottom:16px; font-size:13px; }}
    .controls {{ display:flex; gap:10px; flex-wrap:wrap; margin-bottom:16px; }}
    input[type="search"] {{ background:var(--surface); color:var(--text); border:1px solid var(--border); border-radius:10px; padding:8px 12px; min-width:260px; }}
    .card {{ background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:16px; margin-bottom:16px; }}
    table {{ width:100%; border-collapse:collapse; font-size:13px; margin-top:10px; }}
    th, td {{ border:1px solid var(--border); padding:8px 10px; text-align:left; }}
    th {{ color:var(--accent); }}
    .meta {{ font-size:12px; color:var(--muted); }}
  </style>
</head>
<body data-theme="dark-databricks">
  <div class="wrap">
    <div class="topbar">
      <div>
        <h1 style="margin:0 0 4px">{safe_title}</h1>
        <div class="meta">Gerado em {html.escape(generated_at_utc)} · Fábrica Agêntica Databricks v6.1.0</div>
      </div>
      <div class="theme-bar" role="group" aria-label="Selecionar modelo visual">
        <button class="btn" data-theme-btn="mirror" onclick="setTheme('mirror')">Espelho Original</button>
        <button class="btn" data-theme-btn="executive-clean" onclick="setTheme('executive-clean')">Executivo Clean</button>
        <button class="btn" data-theme-btn="operational-drilldown" onclick="setTheme('operational-drilldown')">Operacional Drill-Down</button>
        <button class="btn active" data-theme-btn="dark-databricks" onclick="setTheme('dark-databricks')">Dark Databricks</button>
      </div>
    </div>

    <div class="banner-exec" role="status">
      <strong>Status Factual: EXECUTED — aguardando referência Desktop para HOMOLOGATED.</strong>
      Os dados abaixo vieram de consultas executadas no Databricks (<code>dados.json</code>); compare com o Power BI Desktop via <code>pbi-dax-homologator.py compare</code> antes de homologar.
    </div>

    {currency_banner}
    {blocked_html}

    <div class="controls">
      <input id="searchBox" type="search" placeholder="Filtrar linhas por texto..." oninput="renderDatasets()" aria-label="Filtrar linhas por texto" />
      <button class="btn" onclick="document.getElementById('searchBox').value=''; renderDatasets();">Restaurar filtro</button>
    </div>

    <div id="datasetsRoot"></div>
  </div>

  <script>
    const DATASETS = {data_json_embedded};
    function setTheme(name) {{
      document.body.setAttribute('data-theme', name);
      document.querySelectorAll('[data-theme-btn]').forEach(btn => {{
        btn.classList.toggle('active', btn.getAttribute('data-theme-btn') === name);
      }});
    }}
    function renderDatasets() {{
      const q = (document.getElementById('searchBox').value || '').trim().toLowerCase();
      const root = document.getElementById('datasetsRoot');
      if (!DATASETS.length) {{
        root.innerHTML = '<div class="card">Nenhum dataset válido vinculado (verifique os bloqueios acima).</div>';
        return;
      }}
      root.innerHTML = DATASETS.map(ds => {{
        const filtered = q ? ds.rows.filter(r => Object.values(r).some(v => String(v ?? '').toLowerCase().includes(q))) : ds.rows;
        const head = ds.columns.map(c => '<th>' + c + '</th>').join('');
        const body = filtered.map(r => '<tr>' + ds.columns.map(c => '<td>' + (r[c] ?? '') + '</td>').join('') + '</tr>').join('');
        return '<section class="card">'
          + '<h2 style="margin:0 0 6px;font-size:17px">' + ds.query_id + '</h2>'
          + '<div class="meta">statement_id: <code>' + (ds.statement_id || 'n/a') + '</code> · linhas exibidas: ' + filtered.length + ' / ' + ds.rows_returned + '</div>'
          + '<table><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table>'
          + '</section>';
      }}).join('');
    }}
    renderDatasets();
  </script>
</body>
</html>
"""


def _render_bound_ts(
    *,
    title: str,
    bound_datasets: list[dict[str, Any]],
    blocked_queries: list[dict[str, Any]],
    mixed_currencies: bool,
    currencies_detected: list[str],
    generated_at_utc: str,
) -> str:
    payload = {
        "title": title,
        "generatedAtUtc": generated_at_utc,
        "homologationState": "EXECUTED" if bound_datasets and not blocked_queries else "PENDING",
        "mixedCurrencies": mixed_currencies,
        "currenciesDetected": currencies_detected,
        "datasets": bound_datasets,
        "blockedQueries": blocked_queries,
    }
    return (
        "// Auto-generated by scripts/pbi-bind-data.py (v6.1.0)\n"
        "// Status: EXECUTED — requires Power BI Desktop comparison for HOMOLOGATED\n\n"
        "export interface BoundDatasetRecord {\n"
        "  query_id: string;\n"
        "  visual_ref: string;\n"
        "  statement_id: string;\n"
        "  sql_sha256: string;\n"
        "  rows_returned: number;\n"
        "  total_row_count: number;\n"
        "  columns: string[];\n"
        "  rows: Record<string, unknown>[];\n"
        "}\n\n"
        f"export const BOUND_DASHBOARD_DATA = {json.dumps(payload, indent=2, ensure_ascii=False)} as const;\n"
    )


def bind_consulted_data(
    input_path: str | Path,
    out_dir: str | Path,
    *,
    title: str = "Power BI Migration Dashboard",
) -> dict[str, Any]:
    """Validate consulted Databricks query results and bind them into HTML (4 themes) + React TS."""
    src = Path(input_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    generated_at_utc = datetime.now(UTC).isoformat()

    raw_queries = _load_queries_from_input(src)
    bound_datasets: list[dict[str, Any]] = []
    blocked_queries: list[dict[str, Any]] = []
    all_currencies: set[str] = set()

    for idx, q in enumerate(raw_queries):
        qid = str(q.get("query_id") or f"query_{idx + 1}")
        status = str(q.get("status") or "succeeded").strip().lower()
        if status != "succeeded":
            blocked_queries.append(
                {
                    "query_id": qid,
                    "reason_code": "QUERY_FAILED",
                    "message": str(q.get("error") or f"Status de execução inválido: {status}"),
                }
            )
            continue

        if bool(q.get("truncated")):
            blocked_queries.append(
                {
                    "query_id": qid,
                    "reason_code": "TRUNCATED_RESULT",
                    "message": (
                        f"Resultado truncado ({q.get('rows_returned')} de {q.get('total_row_count')} linhas); "
                        "bloqueado para evitar exibição de totais parciais."
                    ),
                }
            )
            continue

        columns = [str(c) for c in (q.get("columns") or [])]
        raw_rows = list(q.get("rows") or [])
        dict_rows = _normalize_rows(columns, raw_rows)
        if not columns and dict_rows:
            columns = list(dict_rows[0].keys())

        has_non_finite = any(
            _is_non_finite_value(val)
            for row in dict_rows
            for val in row.values()
        )
        if has_non_finite:
            blocked_queries.append(
                {
                    "query_id": qid,
                    "reason_code": "NON_FINITE_NUMERIC_VALUE",
                    "message": "Detectado valor numérico não finito (NaN/Infinity) no resultado consultado.",
                }
            )
            continue

        rows_returned = int(q.get("rows_returned") if q.get("rows_returned") is not None else len(dict_rows))
        total_row_count = int(q.get("total_row_count") if q.get("total_row_count") is not None else rows_returned)
        if rows_returned != total_row_count:
            blocked_queries.append(
                {
                    "query_id": qid,
                    "reason_code": "INCOMPLETE_ROW_COUNT",
                    "message": f"Divergência de linhas retornadas ({rows_returned}) vs total ({total_row_count}).",
                }
            )
            continue

        all_currencies.update(_detect_currencies(columns, dict_rows))
        bound_datasets.append(
            {
                "query_id": qid,
                "visual_ref": str(q.get("visual_ref") or ""),
                "statement_id": str(q.get("statement_id") or ""),
                "sql_sha256": str(q.get("sql_sha256") or ""),
                "rows_returned": rows_returned,
                "total_row_count": total_row_count,
                "columns": columns,
                "rows": dict_rows,
            }
        )

    currencies_detected = sorted(all_currencies)
    mixed_currencies = len(currencies_detected) > 1
    ok = len(bound_datasets) > 0 and len(blocked_queries) == 0
    overall_status = "DATA_BOUND_AWAITING_HOMOLOGATION" if ok else "BLOCKED_INCOMPLETE_DATA"

    html_content = _render_bound_html(
        title=title,
        bound_datasets=bound_datasets,
        blocked_queries=blocked_queries,
        mixed_currencies=mixed_currencies,
        currencies_detected=currencies_detected,
        generated_at_utc=generated_at_utc,
    )
    (out / "bound_dashboard.html").write_text(html_content, encoding="utf-8")

    ts_content = _render_bound_ts(
        title=title,
        bound_datasets=bound_datasets,
        blocked_queries=blocked_queries,
        mixed_currencies=mixed_currencies,
        currencies_detected=currencies_detected,
        generated_at_utc=generated_at_utc,
    )
    (out / "BoundDashboardData.ts").write_text(ts_content, encoding="utf-8")

    report = {
        "ok": ok,
        "status": overall_status,
        "generated_at_utc": generated_at_utc,
        "input_source": str(src),
        "bound_count": len(bound_datasets),
        "blocked_count": len(blocked_queries),
        "mixed_currencies": mixed_currencies,
        "currencies_detected": currencies_detected,
        "bound_queries": [d["query_id"] for d in bound_datasets],
        "blocked_queries": blocked_queries,
        "artifacts": {
            "html": "bound_dashboard.html",
            "typescript": "BoundDashboardData.ts",
            "report": "bind_report.json",
        },
    }
    (out / "bind_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return report
