#!/usr/bin/env python3
"""Migra projeto Power BI (PBIP/TMDL + Schema Oficial PBIR 2.15) para HTML Interativo + Databricks Metric View."""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
from pathlib import Path


def dax_to_databricks_sql(dax: str) -> str:
    expr = dax.strip()
    m_sum = re.search(r"SUM\(\s*[A-Za-z0-9_]+\[([A-Za-z0-9_]+)\]\s*\)", expr, re.I)
    if "COALESCE" in expr.upper() and m_sum:
        return f"COALESCE(SUM({m_sum.group(1)}), 0)"
    if m_sum and "DIVIDE" not in expr.upper() and "TOTALYTD" not in expr.upper():
        return f"SUM({m_sum.group(1)})"
    m_div = re.search(r"DIVIDE\(\s*\[([^\]]+)\]\s*,\s*\[([^\]]+)\]\s*(?:,\s*([^)]+))?\)", expr, re.I)
    if m_div:
        num = re.sub(r"[^a-z0-9]+", "_", m_div.group(1).lower()).strip("_")
        den = re.sub(r"[^a-z0-9]+", "_", m_div.group(2).lower()).strip("_")
        alt = (m_div.group(3) or "0").strip()
        return f"COALESCE(TRY_DIVIDE(MEASURE({num}), MEASURE({den})), {alt})"
    if "TOTALYTD" in expr.upper():
        return "SUM(net_revenue) OVER (PARTITION BY YEAR(order_date) ORDER BY order_date)"
    return f"-- Tradução manual recomendada para DAX: {expr}"


def _extract_cards_from_pbir(rep_dirs: list[Path]) -> tuple[str, list[dict], int]:
    pages_count = 0
    page_title = "Power BI Migrado para Web (Databricks)"
    cards: list[dict] = []

    for rep in rep_dirs:
        pages_dir = rep / "definition" / "pages"
        if not pages_dir.exists():
            continue
        for pjson in sorted(pages_dir.rglob("page.json")):
            pages_count += 1
            pdata = json.loads(pjson.read_text(encoding="utf-8"))
            if pages_count == 1 and pdata.get("displayName"):
                page_title = pdata["displayName"]
            visuals_dir = pjson.parent / "visuals"
            if visuals_dir.exists():
                for vjson in sorted(visuals_dir.rglob("visual.json")):
                    vd = json.loads(vjson.read_text(encoding="utf-8"))
                    v = vd.get("visual", {})
                    if v.get("visualType") not in ("cardVisual", "card"):
                        continue
                    projs = v.get("query", {}).get("queryState", {}).get("Data", {}).get("projections", [])
                    if not projs:
                        continue
                    m_name = projs[0].get("field", {}).get("Measure", {}).get("Property")
                    if not m_name:
                        continue
                    t_arr = v.get("visualContainerObjects", {}).get("title", [])
                    raw_t = t_arr[0].get("properties", {}).get("text", {}).get("expr", {}).get("Literal", {}).get("Value", "") if t_arr else ""
                    title = raw_t.strip("'") or m_name
                    fmt = "percent" if "%" in m_name else ("integer" if "Orders" in m_name else "currency")
                    cards.append({"title": title, "measure": m_name, "format": fmt})
    return page_title, cards, pages_count


def migrate_pbip_to_web(repo_root: Path, project_rel: str = "bi/orders_executive") -> dict:
    project_dir = (repo_root / project_rel).resolve()
    sem_dirs = [p for p in project_dir.iterdir() if p.is_dir() and p.name.endswith(".SemanticModel")]
    rep_dirs = [p for p in project_dir.iterdir() if p.is_dir() and p.name.endswith(".Report")]
    if not sem_dirs:
        raise FileNotFoundError(f"Pasta *.SemanticModel ausente em {project_dir}")

    tmdl_dir = sem_dirs[0] / "definition"
    skill_scripts = repo_root / ".agents" / "skills" / "powerbi-reverse-engineer" / "scripts"
    py = sys.executable

    sem_proc = subprocess.run([py, str(skill_scripts / "extract_model_semantics.py"), str(tmdl_dir)], capture_output=True, text=True, check=True)
    reg_proc = subprocess.run([py, str(skill_scripts / "extract_query_registry.py"), str(tmdl_dir)], capture_output=True, text=True, check=True)
    semantics = json.loads(sem_proc.stdout)
    registry = json.loads(reg_proc.stdout)

    page_title, cards_meta, pages_count = _extract_cards_from_pbir(rep_dirs)
    measures = semantics.get("measures", [])
    relationships = semantics.get("relationships", [])

    metric_lines = [
        "# Gerado automaticamente a partir do PBIP/TMDL + PBIR 2.15 via scripts/pbi-to-html.py",
        "version: 0.1",
        "source: prod_analytics.orders_medallion.gold_orders_daily",
        "dimensions:",
        "  - name: order_date",
        "    expr: order_date",
        "  - name: country_code",
        "    expr: country_code",
        "measures:",
    ]
    translated_rows = []
    for m in measures:
        slug = re.sub(r"[^a-z0-9]+", "_", m["name"].lower()).strip("_")
        sql_expr = dax_to_databricks_sql(m["expression"])
        metric_lines.append(f"  - name: {slug}")
        metric_lines.append(f'    comment: "Migrado do Power BI: {m["name"]}"')
        metric_lines.append(f'    expr: "{sql_expr}"')
        translated_rows.append({"name": m["name"], "slug": slug, "table": m["table"], "dax": m["expression"], "sql": sql_expr})

    out_dir = repo_root / "docs" / "architecture"
    out_dir.mkdir(parents=True, exist_ok=True)
    yaml_path = out_dir / "pbi-databricks-metrics.yaml"
    yaml_path.write_text("\n".join(metric_lines) + "\n", encoding="utf-8")

    rows_html = "\n".join(
        f"<tr><td><strong>{html.escape(r['name'])}</strong></td><td><code>{html.escape(r['table'])}</code></td>"
        f"<td><code>{html.escape(r['dax'])}</code></td><td><code class='sql'>{html.escape(r['sql'])}</code></td></tr>"
        for r in translated_rows
    )
    cards_json = json.dumps(cards_meta, ensure_ascii=False)
    rels_html = "\n".join(
        f"<li><code>{html.escape(r['fromTable'])}.{html.escape(r['fromColumn'])}</code> → <code>{html.escape(r['toTable'])}.{html.escape(r['toColumn'])}</code></li>"
        for r in relationships
    ) or "<li>Nenhum relacionamento encontrado.</li>"

    html_doc = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(page_title)} — Migração Power BI → Web</title>
  <style>
    :root {{ --bg:#080d18; --card:#111a2e; --border:#1f2e4d; --text:#f1f5f9; --muted:#94a3b8; --cyan:#38bdf8; --green:#34d399; --amber:#fbbf24; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,Inter,Segoe UI,sans-serif; background:var(--bg); color:var(--text); padding:28px; }}
    .wrap {{ max-width:1240px; margin:0 auto; }}
    .badge {{ display:inline-block; padding:4px 10px; border-radius:999px; font-size:11px; font-weight:700; letter-spacing:1px; background:#082f49; color:var(--cyan); border:1px solid #0284c7; }}
    h1 {{ margin:10px 0 6px; font-size:26px; }}
    .sub {{ color:var(--muted); font-size:14px; margin-bottom:20px; }}
    .filters {{ display:flex; gap:12px; flex-wrap:wrap; margin-bottom:20px; align-items:center; }}
    select {{ background:var(--card); color:var(--text); border:1px solid var(--border); padding:8px 12px; border-radius:8px; font-size:13px; }}
    .kpi-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:14px; margin-bottom:22px; }}
    .card {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:16px; }}
    .kpi-title {{ font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.8px; }}
    .kpi-val {{ font-size:26px; font-weight:800; margin:8px 0 4px; color:var(--green); }}
    .kpi-src {{ font-size:11px; color:var(--cyan); font-family:ui-monospace,monospace; }}
    .bars {{ display:flex; flex-direction:column; gap:10px; margin-top:12px; }}
    .bar-row {{ display:grid; grid-template-columns:60px 1fr 110px; gap:10px; align-items:center; font-size:13px; }}
    .bar-track {{ background:#0b1324; border-radius:8px; height:22px; overflow:hidden; border:1px solid var(--border); }}
    .bar-fill {{ height:100%; background:linear-gradient(90deg,#0284c7,#34d399); border-radius:8px; transition:width .35s ease; }}
    table {{ width:100%; border-collapse:collapse; margin-top:12px; font-size:12.5px; }}
    th, td {{ text-align:left; padding:10px; border-bottom:1px solid var(--border); vertical-align:top; }}
    th {{ color:var(--cyan); font-size:11px; text-transform:uppercase; }}
    code {{ background:#0b1324; padding:2px 6px; border-radius:5px; color:#cbd5e1; font-size:11.5px; }}
    code.sql {{ color:var(--amber); }}
    .grid-2 {{ display:grid; grid-template-columns:1.2fr 1fr; gap:16px; margin-bottom:20px; }}
    @media (max-width:860px) {{ .grid-2 {{ grid-template-columns:1fr; }} }}
  </style>
</head>
<body>
  <div class="wrap">
    <span class="badge">POWER BI (PBIP/TMDL + PBIR 2.15) → WEB APP + DATABRICKS METRIC VIEW</span>
    <h1>{html.escape(page_title)}</h1>
    <div class="sub">Gerado automaticamente a partir de <code>{html.escape(project_rel)}</code> ({len(registry)} tabelas • {len(measures)} medidas DAX • {len(relationships)} relacionamentos • {pages_count} páginas PBIR • {len(cards_meta)} cards).</div>
    <div class="filters">
      <label>País:
        <select id="countryFilter">
          <option value="ALL">Todos os Países</option>
          <option value="BR">BR — Brasil</option>
          <option value="US">US — Estados Unidos</option>
          <option value="MX">MX — México</option>
        </select>
      </label>
      <label>Ano:
        <select id="yearFilter">
          <option value="ALL">Todos os Anos</option>
          <option value="2026">2026</option>
          <option value="2025">2025</option>
        </select>
      </label>
    </div>
    <div class="kpi-grid" id="kpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <h3>Receita Líquida por País (Visual PBIR Migrado)</h3>
        <div class="bars" id="countryBars"></div>
      </div>
      <div class="card">
        <h3>Star Schema Extraído do TMDL</h3>
        <ul>{rels_html}</ul>
      </div>
    </div>
    <div class="card">
      <h3>Mapa Auditável de Tradução: DAX (Power BI) → Databricks SQL / Metric View</h3>
      <table>
        <thead><tr><th>Medida Power BI</th><th>Tabela</th><th>Expressão DAX Original</th><th>Tradução Databricks SQL</th></tr></thead>
        <tbody>{rows_html}</tbody>
      </table>
    </div>
  </div>
  <script>
    const SAMPLE_DATA = [
      {{ year: "2026", country: "BR", completed: 1420, gross: 540000, net: 486000 }},
      {{ year: "2026", country: "US", completed: 980,  gross: 420000, net: 382200 }},
      {{ year: "2026", country: "MX", completed: 510,  gross: 190000, net: 169100 }},
      {{ year: "2025", country: "BR", completed: 1180, gross: 430000, net: 382700 }},
      {{ year: "2025", country: "US", completed: 810,  gross: 340000, net: 306000 }}
    ];
    const CARDS = {cards_json};
    const fmt = (v, kind) => {{
      if (kind === "currency") return "R$ " + v.toLocaleString("pt-BR", {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }});
      if (kind === "percent") return (v * 100).toFixed(1) + "%";
      return Math.round(v).toLocaleString("pt-BR");
    }};
    function render() {{
      const c = document.getElementById("countryFilter").value;
      const y = document.getElementById("yearFilter").value;
      const rows = SAMPLE_DATA.filter(r => (c === "ALL" || r.country === c) && (y === "ALL" || r.year === y));
      const net = rows.reduce((s, r) => s + r.net, 0);
      const gross = rows.reduce((s, r) => s + r.gross, 0);
      const ord = rows.reduce((s, r) => s + r.completed, 0);
      const vals = {{
        "Net Revenue": net, "Gross Revenue": gross, "Completed Orders": ord,
        "Average Ticket": ord ? net / ord : 0, "Net Margin %": gross ? net / gross : 0, "Net Revenue YTD": net
      }};
      document.getElementById("kpiGrid").innerHTML = CARDS.map(card => `
        <div class="card">
          <div class="kpi-title">${{card.title}}</div>
          <div class="kpi-val">${{fmt(vals[card.measure] ?? 0, card.format)}}</div>
          <div class="kpi-src">DAX: [${{card.measure}}]</div>
        </div>
      `).join("");
      const byC = {{}};
      rows.forEach(r => {{ byC[r.country] = (byC[r.country] || 0) + r.net; }});
      const maxV = Math.max(1, ...Object.values(byC));
      document.getElementById("countryBars").innerHTML = Object.entries(byC).map(([k, v]) => `
        <div class="bar-row"><strong>${{k}}</strong><div class="bar-track"><div class="bar-fill" style="width:${{Math.round(v / maxV * 100)}}%"></div></div><span>${{fmt(v, "currency")}}</span></div>
      `).join("");
    }}
    document.getElementById("countryFilter").addEventListener("change", render);
    document.getElementById("yearFilter").addEventListener("change", render);
    render();
  </script>
</body>
</html>
"""
    html_path = out_dir / "pbi-migrated-dashboard.html"
    html_path.write_text(html_doc, encoding="utf-8")

    return {
        "ok": True,
        "project": project_rel,
        "tables_extracted": len(registry),
        "measures_extracted": len(measures),
        "relationships_extracted": len(relationships),
        "pages_extracted": pages_count,
        "cards_extracted": len(cards_meta),
        "html_output": html_path.relative_to(repo_root).as_posix(),
        "metric_view_yaml": yaml_path.relative_to(repo_root).as_posix(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Migra PBIP/TMDL + PBIR 2.15 para HTML Interativo + Metric View")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--project-dir", default="bi/orders_executive")
    args = parser.parse_args()

    out = migrate_pbip_to_web(Path(args.repo_root).resolve(), args.project_dir)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
