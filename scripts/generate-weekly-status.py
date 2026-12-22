"""Weekly Status Generator (Executive Management Slides HTML + Technical Markdown/Brief-Spec).

100% deterministic over canonical Git truth — zero hallucination:
- Reads delivery-graph/graph.json (demands, nodes, evidence, gaps)
- Reads .intentwise/{drafts,ready,active,completed}
- Reads .whyloom/decisions/ and delivery-graph/learnings/
- Reads delivery-graph/sync/ado.json (Azure DevOps Work Item links)
- Runs live Data Quality (dq_runner) and FinOps (finops_gate) status checks
- Reads `git log` for the last N days

Outputs into `docs/reports/weekly/<YYYY-Www>/` (and updates `docs/reports/weekly/latest-*`):
1. `weekly-executive-slides.html` — Non-technical executive presentation for leadership/management
2. `weekly-technical-status.md` — Technical weekly report with Brief-Spec Orient summary
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import html
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

# Allow importing local package when invoked directly
REPO_SRC = Path(__file__).resolve().parents[1] / "src"
if str(REPO_SRC) not in sys.path:
    sys.path.insert(0, str(REPO_SRC))

from databricks_factory.finops.finops_gate import evaluate_finops  # noqa: E402
from databricks_factory.quality.dq_runner import evaluate_contract  # noqa: E402


def read_json_safe(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def list_md(folder: Path) -> list[str]:
    if not folder.exists():
        return []
    return sorted(p.name for p in folder.glob("*.md") if not p.name.startswith("."))


def get_recent_commits(repo_root: Path, days: int = 7) -> list[dict[str, str]]:
    try:
        out = subprocess.check_output(
            [
                "git",
                "-C",
                str(repo_root),
                "log",
                f"--since={days} days ago",
                "--pretty=format:%h|%ad|%an|%s",
                "--date=short",
                "-n",
                "20",
            ],
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        return []
    commits: list[dict[str, str]] = []
    for line in out.strip().splitlines():
        parts = line.split("|", 3)
        if len(parts) == 4:
            commits.append({"hash": parts[0], "date": parts[1], "author": parts[2], "subject": parts[3]})
    return commits


def collect_weekly_data(repo_root: Path, days: int = 7) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    iso_year, iso_week, _ = now.isocalendar()
    week_id = f"{iso_year}-W{iso_week:02d}"

    graph = read_json_safe(repo_root / "delivery-graph" / "graph.json")
    ado_sync = read_json_safe(repo_root / "delivery-graph" / "sync" / "ado.json")
    nodes = graph.get("nodes", [])
    demands = graph.get("demands", [])
    gaps = graph.get("gaps", [])

    done_nodes = [n for n in nodes if n.get("status") == "done"]
    active_nodes = [n for n in nodes if n.get("status") in {"in_progress", "ready", "review", "verified"}]
    blocked_nodes = [n for n in nodes if n.get("status") == "blocked"]
    open_gaps = [g for g in gaps if g.get("status") != "resolved"]

    intentwise = {
        "drafts": list_md(repo_root / ".intentwise" / "drafts"),
        "ready": list_md(repo_root / ".intentwise" / "ready"),
        "active": list_md(repo_root / ".intentwise" / "active"),
        "completed": list_md(repo_root / ".intentwise" / "completed"),
    }
    decisions = list_md(repo_root / ".whyloom" / "decisions")
    learnings = list_md(repo_root / "delivery-graph" / "learnings")
    commits = get_recent_commits(repo_root, days=days)

    contract_path = repo_root / "src" / "databricks_factory" / "contracts" / "orders_contract.yaml"
    dq = evaluate_contract(contract_path) if contract_path.exists() else {"passed": False}

    budget_path = repo_root / "src" / "databricks_factory" / "contracts" / "finops_budget.yaml"
    finops = evaluate_finops(repo_root, budget_path) if budget_path.exists() else {"passed": False}

    completion_pct = round((len(done_nodes) / len(nodes)) * 100) if nodes else 0

    return {
        "week_id": week_id,
        "generated_at": now.strftime("%Y-%m-%d %H:%M UTC"),
        "days": days,
        "project": graph.get("graph", {}).get("title") or repo_root.name,
        "completion_pct": completion_pct,
        "demands": demands,
        "nodes": nodes,
        "done_nodes": done_nodes,
        "active_nodes": active_nodes,
        "blocked_nodes": blocked_nodes,
        "open_gaps": open_gaps,
        "intentwise": intentwise,
        "decisions": decisions,
        "learnings": learnings,
        "ado_sync": ado_sync,
        "commits": commits,
        "dq": dq,
        "finops": finops,
    }


def render_technical_markdown(d: dict[str, Any]) -> str:
    ado_nodes = d["ado_sync"].get("nodes", {})
    parent_pbi = d["ado_sync"].get("parent_work_item_id") or "não vinculado"
    dq_ok = d["dq"].get("passed", False)
    fin_ok = d["finops"].get("passed", False)

    lines: list[str] = [
        f"# Status Semanal Técnico — {d['project']} ({d['week_id']})",
        "",
        f"**Gerado em:** {d['generated_at']} · **Janela:** últimos {d['days']} dias · **Progresso:** {len(d['done_nodes'])}/{len(d['nodes'])} nós ({d['completion_pct']}%)",
        "",
        "<!-- briefspec:checkpoint:v1 -->",
        "## Resumo Executivo Orient (30 segundos)",
        f"- **Onde estamos:** {len(d['done_nodes'])}/{len(d['nodes'])} entregas provadas (`done`), {len(d['active_nodes'])} em andamento, {len(d['blocked_nodes'])} bloqueadas, {len(d['open_gaps'])} lacunas abertas.",
        f"- **Qualidade & FinOps:** Data Quality = `{'PASS' if dq_ok else 'FAIL'}` · FinOps Guardrails = `{'PASS' if fin_ok else 'FAIL'}` · Azure Boards Parent PBI = `{parent_pbi}`.",
        f"- **Memória & Aprendizados:** {len(d['decisions'])} decisão(ões) Whyloom · {len(d['learnings'])} aprendizado(s) `/dge-compound` · {len(d['commits'])} commit(s) na janela.",
        "<!-- /briefspec -->",
        "",
        "## 1. Atividades e Nós do Grafo (DGE + Azure DevOps)",
        "",
        "| Nó | Título | Status | Card Azure DevOps |",
        "| :--- | :--- | :---: | :--- |",
    ]

    for n in d["nodes"]:
        nid = n["id"]
        ado_id = ado_nodes.get(nid, {}).get("ado_task_id", "—")
        lines.append(f"| `{nid}` | {n.get('title', '')} | `{n.get('status', '')}` | `{ado_id}` |")
    if not d["nodes"]:
        lines.append("| — | Nenhum nó registrado ainda | — | — |")

    lines += [
        "",
        "## 2. Qualidade de Dados (L2) & FinOps",
        f"- **Data Quality (`orders_contract.yaml`):** `{'PASS' if dq_ok else 'FAIL'}` — métricas: `{json.dumps(d['dq'].get('metrics', {}))}`",
        f"- **FinOps (`finops_budget.yaml`):** `{'PASS' if fin_ok else 'FAIL'}` — centro de custo: `{d['finops'].get('cost_center', 'N/A')}`, orçamentos: `{json.dumps(d['finops'].get('budgets', {}))}`",
        "",
        "## 3. Contratos, Decisões & Aprendizados",
        f"- **Contratos Intentwise concluídos:** {', '.join(f'`{c}`' for c in d['intentwise']['completed']) or 'nenhum'}",
        f"- **Decisões Whyloom (`DEC-*`):** {', '.join(f'`{c}`' for c in d['decisions']) or 'nenhuma'}",
        f"- **Aprendizados DGE (`learnings/`):** {', '.join(f'`{c}`' for c in d['learnings']) or 'nenhum'}",
        "",
        "## 4. Histórico de Commits da Semana",
        "",
    ]
    for c in d["commits"][:10]:
        lines.append(f"- `{c['hash']}` ({c['date']}) — {c['subject']}")
    if not d["commits"]:
        lines.append("- Nenhum commit registrado na janela.")

    return "\n".join(lines) + "\n"


def render_executive_html(d: dict[str, Any]) -> str:
    esc = html.escape
    dq_ok = d["dq"].get("passed", False)
    fin_ok = d["finops"].get("passed", False)
    overall_color = "#3fb950" if (dq_ok and fin_ok and not d["blocked_nodes"]) else "#f5b042"
    overall_label = "NO PRAZO • SAUDÁVEL" if (dq_ok and fin_ok and not d["blocked_nodes"]) else "ATENÇÃO NECESSÁRIA"
    parent_pbi = d["ado_sync"].get("parent_work_item_id") or "Dry-Run (pronto p/ vincular)"

    done_items = "".join(
        f"<li><strong>{esc(n['id'])}</strong> — {esc(n.get('title', ''))} <span class='tag ok'>Provado</span></li>"
        for n in d["done_nodes"]
    ) or "<li>Nenhuma entrega concluída nesta janela.</li>"

    pending_items = "".join(
        f"<li><strong>{esc(n['id'])}</strong> — {esc(n.get('title', ''))} <span class='tag warn'>{esc(n.get('status', ''))}</span></li>"
        for n in (d["active_nodes"] + d["blocked_nodes"])
    ) or "<li>Nenhuma atividade pendente ou bloqueada — fila limpa!</li>"

    decisions_html = "".join(f"<li><code>{esc(x)}</code></li>" for x in d["decisions"]) or "<li>Nenhuma nova decisão registrada.</li>"
    learnings_html = "".join(f"<li><code>{esc(x)}</code></li>" for x in d["learnings"]) or "<li>Nenhum novo aprendizado registrado.</li>"

    budgets = d["finops"].get("budgets", {})

    return f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Status Semanal Executivo — {esc(d['project'])} ({esc(d['week_id'])})</title>
  <style>
    :root {{ --bg:#080c12; --surface:#0f1622; --s2:#172133; --border:#26344b; --text:#e8eff9; --muted:#90a2bd; --cyan:#00d4ff; --green:#3fb950; --amber:#f5b042; --purple:#a78bfa; }}
    * {{ box-sizing:border-box; }}
    html,body {{ margin:0; background:var(--bg); color:var(--text); font-family:-apple-system,BlinkMacSystemFont,'Inter',sans-serif; scroll-snap-type:y mandatory; scroll-behavior:smooth; }}
    .bar {{ position:fixed; top:0; left:0; right:0; z-index:20; display:flex; justify-content:space-between; align-items:center; padding:12px 24px; background:rgba(8,12,18,.9); border-bottom:1px solid var(--border); backdrop-filter:blur(8px); }}
    .bar strong {{ color:var(--cyan); font-size:13px; letter-spacing:.04em; }}
    .pill {{ padding:4px 10px; border-radius:999px; font-size:11px; font-weight:800; background:rgba(63,185,80,.16); color:{overall_color}; border:1px solid {overall_color}; }}
    section {{ min-height:100vh; scroll-snap-align:start; padding:82px 44px 36px; max-width:1180px; margin:0 auto; display:flex; flex-direction:column; justify-content:center; }}
    .eyebrow {{ font-size:12px; font-weight:800; text-transform:uppercase; letter-spacing:.1em; color:var(--cyan); margin-bottom:8px; }}
    h1 {{ font-size:clamp(28px,4vw,46px); margin:0 0 12px; }}
    h2 {{ font-size:clamp(22px,3vw,32px); margin:0 0 14px; }}
    .lead {{ color:var(--muted); font-size:17px; max-width:820px; line-height:1.55; margin:0 0 22px; }}
    .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:14px; margin-top:10px; }}
    .kpi {{ background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:18px; }}
    .kpi .v {{ font-size:30px; font-weight:800; color:var(--green); }}
    .kpi .l {{ font-size:12px; color:var(--muted); margin-top:4px; }}
    .grid-2 {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(320px,1fr)); gap:18px; }}
    .card {{ background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:20px; }}
    .card h3 {{ margin:0 0 10px; font-size:15px; color:var(--cyan); text-transform:uppercase; letter-spacing:.04em; }}
    ul {{ margin:0; padding-left:18px; line-height:1.75; font-size:14px; color:var(--text); }}
    .tag {{ font-size:11px; font-weight:700; padding:2px 7px; border-radius:999px; margin-left:6px; }}
    .tag.ok {{ background:rgba(63,185,80,.18); color:var(--green); }}
    .tag.warn {{ background:rgba(245,176,66,.18); color:var(--amber); }}
    code {{ background:var(--s2); color:var(--cyan); padding:2px 6px; border-radius:5px; font-size:12px; }}
    @media print {{ .bar {{ display:none; }} section {{ page-break-after:always; min-height:auto; }} }}
  </style>
</head>
<body>
  <header class="bar">
    <strong>STATUS SEMANAL EXECUTIVO • {esc(d['project'])} ({esc(d['week_id'])})</strong>
    <span class="pill">{overall_label}</span>
  </header>

  <section>
    <div class="eyebrow">Resumo para Gestão • {esc(d['generated_at'])}</div>
    <h1>Andamento Semanal da Fábrica de Dados</h1>
    <p class="lead">
      Relatório gerado automaticamente direto das provas físicas do repositório (zero preenchimento manual):
      consolidamos entregas comprovadas, qualidade dos números, controle de custos FinOps e próximos passos.
    </p>
    <div class="kpis">
      <div class="kpi"><div class="v">{d['completion_pct']}%</div><div class="l">Progresso Geral ({len(d['done_nodes'])}/{len(d['nodes'])} atividades provadas)</div></div>
      <div class="kpi"><div class="v" style="color:{'#3fb950' if dq_ok else '#f5b042'}">{'OK' if dq_ok else 'ATENÇÃO'}</div><div class="l">Qualidade de Dados &amp; Reconciliação</div></div>
      <div class="kpi"><div class="v" style="color:{'#3fb950' if fin_ok else '#f5b042'}">{'OK' if fin_ok else 'ATENÇÃO'}</div><div class="l">FinOps (Teto Dev: US$ {budgets.get('max_monthly_usd_dev', '—')}/mês)</div></div>
      <div class="kpi"><div class="v" style="color:var(--cyan)">{len(d['blocked_nodes'])}</div><div class="l">Bloqueios Críticos • Azure Boards: {esc(str(parent_pbi))}</div></div>
    </div>
  </section>

  <section>
    <div class="eyebrow">Entregas &amp; Pendências da Semana</div>
    <h2>O que Ficou Pronto com Prova vs. O que Vem a Seguir</h2>
    <div class="grid-2">
      <div class="card">
        <h3>Concluído e Comprovado ({len(d['done_nodes'])})</h3>
        <ul>{done_items}</ul>
      </div>
      <div class="card">
        <h3>Em Andamento / Decisões Pendentes ({len(d['active_nodes']) + len(d['blocked_nodes'])})</h3>
        <ul>{pending_items}</ul>
      </div>
    </div>
  </section>

  <section>
    <div class="eyebrow">Governança, Memória &amp; FinOps</div>
    <h2>Decisões Registradas, Aprendizados &amp; Custos Controlados</h2>
    <div class="grid-2">
      <div class="card">
        <h3>Decisões Arquiteturais (Whyloom)</h3>
        <ul>{decisions_html}</ul>
        <h3 style="margin-top:16px">Aprendizados Reaproveitados (DGE)</h3>
        <ul>{learnings_html}</ul>
      </div>
      <div class="card">
        <h3>Resumo FinOps &amp; Próximo Passo</h3>
        <ul>
          <li><strong>Centro de Custo:</strong> <code>{esc(str(d['finops'].get('cost_center', 'N/A')))}</code></li>
          <li><strong>Teto DBU Dev:</strong> {esc(str(budgets.get('max_daily_dbu_dev', '—')))} DBUs/dia (Serverless obrigatório)</li>
          <li><strong>Teto Tokens IA / Demanda:</strong> US$ {esc(str(budgets.get('max_estimated_usd_per_demand', '—')))}</li>
          <li><strong>Commits auditados na semana:</strong> {len(d['commits'])} commit(s)</li>
          <li><strong>Próximo marco recomendado:</strong> Conectar <code>warehouse_id</code> e aprovar deploy em <code>dev</code> via Azure DevOps / GitHub Actions.</li>
        </ul>
      </div>
    </div>
  </section>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate Weekly Executive + Technical Status Reports")
    parser.add_argument("--repo-root", default=".", help="Repository root")
    parser.add_argument("--days", type=int, default=7, help="Lookback window in days")
    args = parser.parse_args(argv)

    root = Path(args.repo_root).resolve()
    data = collect_weekly_data(root, days=args.days)

    out_dir = root / "docs" / "reports" / "weekly" / data["week_id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    latest_dir = root / "docs" / "reports" / "weekly"

    tech_md = render_technical_markdown(data)
    exec_html = render_executive_html(data)

    tech_path = out_dir / "weekly-technical-status.md"
    exec_path = out_dir / "weekly-executive-slides.html"
    tech_path.write_text(tech_md, encoding="utf-8")
    exec_path.write_text(exec_html, encoding="utf-8")

    # Also refresh stable latest pointers for the Cockpit iframe & quick sharing
    (latest_dir / "latest-technical-status.md").write_text(tech_md, encoding="utf-8")
    (latest_dir / "latest-executive-slides.html").write_text(exec_html, encoding="utf-8")

    print(
        json.dumps(
            {
                "ok": True,
                "week_id": data["week_id"],
                "completion_pct": data["completion_pct"],
                "executive_slides": str(exec_path.relative_to(root)),
                "technical_report": str(tech_path.relative_to(root)),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
