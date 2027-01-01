"""Weekly Status Generator (Executive Management Slides HTML + Technical Markdown/Brief-Spec).

100% deterministic over canonical Git truth — zero hallucination:
- Reads delivery-graph/graph.json (DGE-IF demands, nodes, evidence, gaps)
- OR reads tasks/_state.yaml + tasks/T-*.md frontmatter (EDD Task-Specs)
- Reads .intentwise/{drafts,ready,active,completed}
- Reads .whyloom/decisions/ and delivery-graph/learnings/
- Reads delivery-graph/sync/ado.json (Azure DevOps Work Item links)
- Reads docs/GENIE-PARITY-PROOF.json for proof freshness
- Runs live Data Quality (dq_runner) and FinOps (finops_gate) status checks
- Audits `git log` for the last N days and flags protected commits lacking DEM-### / T-YYYYMMDD-* / FLOW-WAIVER

Outputs into `docs/reports/weekly/<YYYY-Www>/` (and updates `docs/reports/weekly/latest-*`):
1. `weekly-executive-slides.html` — Non-technical executive presentation for leadership/management
2. `weekly-technical-status.md` — Technical weekly report with Brief-Spec Orient summary
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

# Allow importing local package when invoked directly
REPO_SRC = Path(__file__).resolve().parents[1] / "src"
if str(REPO_SRC) not in sys.path:
    sys.path.insert(0, str(REPO_SRC))

from databricks_factory.finops.finops_gate import evaluate_finops
from databricks_factory.quality.dq_runner import evaluate_contract

PROTECTED_PREFIXES = ("src/", "resources/", "apps/", "ontology/")
FLOW_ID_RE = re.compile(r"(DEM-\d{3,}|T-\d{8}-[a-z0-9-]+|FLOW-WAIVER:|\[RETROATIVO\])", re.IGNORECASE)
GENIE_PROOF_MAX_AGE_DAYS = 7


def read_json_safe(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def list_md(folder: Path) -> list[str]:
    if not folder.exists():
        return []
    return sorted(p.name for p in folder.glob("*.md") if not p.name.startswith("."))


def _parse_frontmatter(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    if not text.startswith("---"):
        return {}
    end_idx = text.find("\n---", 3)
    if end_idx == -1:
        return {}
    raw = text[3:end_idx]
    meta: dict[str, Any] = {}
    for line in raw.splitlines():
        if ":" not in line or line.startswith((" ", "-")):
            continue
        k, v = line.split(":", 1)
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        if val.lower() == "true":
            meta[key] = True
        elif val.lower() == "false":
            meta[key] = False
        else:
            meta[key] = val
    return meta


def load_edd_tasks(repo_root: Path) -> list[dict[str, Any]]:
    state_path = repo_root / "tasks" / "_state.yaml"
    if not state_path.exists():
        return []

    raw_tasks: list[dict[str, Any]] = []
    try:
        import yaml  # type: ignore

        parsed = yaml.safe_load(state_path.read_text(encoding="utf-8")) or {}
        if isinstance(parsed, dict) and isinstance(parsed.get("tasks"), list):
            raw_tasks = [t for t in parsed["tasks"] if isinstance(t, dict) and t.get("id")]
    except (ImportError, OSError, ValueError):
        current: dict[str, Any] | None = None
        for line in state_path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s.startswith("- id:"):
                if current:
                    raw_tasks.append(current)
                current = {"id": s.split(":", 1)[1].strip()}
            elif current and ":" in s and not s.startswith("#") and not s.startswith("- "):
                if line.startswith("  "):
                    k, v = s.split(":", 1)
                    current[k.strip()] = v.strip()
                else:
                    raw_tasks.append(current)
                    current = None
        if current:
            raw_tasks.append(current)

    nodes: list[dict[str, Any]] = []
    for item in raw_tasks:
        tid = str(item.get("id", "")).strip()
        if not tid:
            continue
        rel_path = str(item.get("path", f"tasks/{tid}.md")).strip()
        fm = _parse_frontmatter(repo_root / rel_path)
        raw_status = str(item.get("status") or fm.get("status") or "ready").strip()
        title = str(fm.get("title") or tid).strip()
        accepted = fm.get("accepted")
        # B2: Task-Spec com accepted: true transiciona para status efetivo 'done' no relatório semanal
        status = "done" if accepted is True else raw_status
        nodes.append(
            {
                "id": tid,
                "title": title,
                "status": status,
                "raw_status": raw_status,
                "path": rel_path,
                "accepted": accepted,
                "source": "edd-task-spec",
            }
        )
    return nodes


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
    except (OSError, subprocess.SubprocessError):
        return []
    commits: list[dict[str, str]] = []
    for line in out.strip().splitlines():
        parts = line.split("|", 3)
        if len(parts) == 4:
            commits.append({"hash": parts[0], "date": parts[1], "author": parts[2], "subject": parts[3]})
    return commits


def get_untracked_commits(repo_root: Path, days: int = 7) -> list[dict[str, Any]]:
    try:
        out = subprocess.check_output(
            [
                "git",
                "-C",
                str(repo_root),
                "log",
                f"--since={days} days ago",
                "--pretty=format:COMMIT|%h|%ad|%s",
                "--date=short",
                "--name-only",
                "-n",
                "30",
            ],
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return []

    untracked: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    def _flush(entry: dict[str, Any] | None) -> None:
        if not entry:
            return
        protected = [f for f in entry["files"] if f.startswith(PROTECTED_PREFIXES)]
        if protected and not FLOW_ID_RE.search(entry["subject"]):
            untracked.append(
                {
                    "hash": entry["hash"],
                    "date": entry["date"],
                    "subject": entry["subject"],
                    "protected_files": protected[:5],
                }
            )

    for line in out.splitlines():
        if line.startswith("COMMIT|"):
            _flush(current)
            parts = line.split("|", 3)
            current = {
                "hash": parts[1] if len(parts) > 1 else "",
                "date": parts[2] if len(parts) > 2 else "",
                "subject": parts[3] if len(parts) > 3 else "",
                "files": [],
            }
        elif current is not None and line.strip():
            current["files"].append(line.strip())
    _flush(current)
    return untracked


def _inspect_genie_proof(repo_root: Path, now: datetime) -> dict[str, Any]:
    proof = read_json_safe(repo_root / "docs" / "GENIE-PARITY-PROOF.json")
    raw_ts = proof.get("validated_at") or proof.get("generated_at") or proof.get("timestamp")
    if not raw_ts:
        return {"present": False, "expired": True, "expires_at": None, "ok": False}
    try:
        ts_str = str(raw_ts).strip()
        if ts_str.endswith("Z"):
            ts_str = ts_str[:-1] + "+00:00"
        dt = datetime.fromisoformat(ts_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        expires_at = dt + timedelta(days=GENIE_PROOF_MAX_AGE_DAYS)
        days_left = (expires_at - now).total_seconds() / 86400.0
        return {
            "present": True,
            "ok": bool(proof.get("ok", False)),
            "expired": days_left <= 0,
            "days_left": round(days_left, 1),
            "expires_at": expires_at.strftime("%Y-%m-%d %H:%M UTC"),
        }
    except ValueError:
        return {"present": True, "expired": True, "expires_at": None, "ok": False}


def compute_next_milestone(
    *,
    work_source: str,
    done_nodes: list[dict[str, Any]],
    active_nodes: list[dict[str, Any]],
    blocked_nodes: list[dict[str, Any]],
    untracked_commits: list[dict[str, Any]],
    genie_proof: dict[str, Any],
) -> str:
    if blocked_nodes:
        ids = ", ".join(n["id"] for n in blocked_nodes[:3])
        return f"Desbloquear {len(blocked_nodes)} item(ns) bloqueado(s): {ids}."

    pending_acceptance = [n for n in (active_nodes + done_nodes) if n.get("accepted") is not True]
    if work_source == "edd-task-spec" and pending_acceptance:
        sample = ", ".join(n["id"] for n in pending_acceptance[:2])
        return (
            f"Revisar e concluir autoaceite autorizado para {len(pending_acceptance)} "
            f"Task-Spec(s) pendente(s) (ex.: {sample})."
        )

    if active_nodes:
        ids = ", ".join(n["id"] for n in active_nodes[:3])
        return f"Concluir e provar {len(active_nodes)} entrega(s) em andamento ({ids})."

    if untracked_commits:
        return (
            f"Regularizar {len(untracked_commits)} commit(s) em caminhos protegidos sem ID de demanda/tarefa "
            f"na janela (registrar no fluxo ou no ledger retroativo)."
        )

    if not genie_proof.get("present") or not genie_proof.get("ok") or genie_proof.get("expired"):
        return "Executar validação ao vivo da Genie (`scripts/genie-parity-validator.py --live`) para renovar a prova."

    if genie_proof.get("days_left") is not None and genie_proof["days_left"] <= 3.0:
        return (
            f"Renovar prova ao vivo da Genie antes do vencimento em {genie_proof['expires_at']} "
            f"({genie_proof['days_left']} dia(s) restante(s))."
        )

    return "Fila atual concluída com provas válidas; aguardar próxima demanda formal via Intake -> Contrato/Task-Spec."


def collect_weekly_data(repo_root: Path, days: int = 7) -> dict[str, Any]:
    now = datetime.now(UTC)
    iso_year, iso_week, _ = now.isocalendar()
    week_id = f"{iso_year}-W{iso_week:02d}"

    graph = read_json_safe(repo_root / "delivery-graph" / "graph.json")
    ado_sync = read_json_safe(repo_root / "delivery-graph" / "sync" / "ado.json")
    dge_nodes = graph.get("nodes", [])
    demands = graph.get("demands", [])
    gaps = graph.get("gaps", [])

    if dge_nodes:
        work_source = "dge-graph"
        nodes = dge_nodes
    else:
        edd_nodes = load_edd_tasks(repo_root)
        if edd_nodes:
            work_source = "edd-task-spec"
            nodes = edd_nodes
        else:
            work_source = "none"
            nodes = []

    done_nodes = [n for n in nodes if n.get("status") == "done"]
    active_nodes = [n for n in nodes if n.get("status") in {"in_progress", "ready", "review", "verified"}]
    blocked_nodes = [n for n in nodes if n.get("status") in {"blocked", "parked"}]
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
    untracked_commits = get_untracked_commits(repo_root, days=days)
    genie_proof = _inspect_genie_proof(repo_root, now)

    contract_path = repo_root / "src" / "databricks_factory" / "contracts" / "orders_contract.yaml"
    dq = evaluate_contract(contract_path) if contract_path.exists() else {"passed": False}

    budget_path = repo_root / "src" / "databricks_factory" / "contracts" / "finops_budget.yaml"
    finops = evaluate_finops(repo_root, budget_path) if budget_path.exists() else {"passed": False}

    completion_pct = round((len(done_nodes) / len(nodes)) * 100) if nodes else 0
    next_milestone = compute_next_milestone(
        work_source=work_source,
        done_nodes=done_nodes,
        active_nodes=active_nodes,
        blocked_nodes=blocked_nodes,
        untracked_commits=untracked_commits,
        genie_proof=genie_proof,
    )

    return {
        "week_id": week_id,
        "generated_at": now.strftime("%Y-%m-%d %H:%M UTC"),
        "days": days,
        "project": graph.get("graph", {}).get("title") or repo_root.name,
        "work_source": work_source,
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
        "untracked_commits": untracked_commits,
        "genie_proof": genie_proof,
        "next_milestone": next_milestone,
        "dq": dq,
        "finops": finops,
    }


def render_technical_markdown(d: dict[str, Any]) -> str:
    ado_nodes = d["ado_sync"].get("nodes", {})
    parent_pbi = d["ado_sync"].get("parent_work_item_id") or "não vinculado"
    dq_ok = d["dq"].get("passed", False)
    fin_ok = d["finops"].get("passed", False)
    source_label = "Grafo DGE (`delivery-graph/graph.json`)" if d["work_source"] == "dge-graph" else (
        "Task-Specs EDD (`tasks/_state.yaml`)" if d["work_source"] == "edd-task-spec" else "Sem fonte de trabalho"
    )
    unit_label = "nós" if d["work_source"] == "dge-graph" else "tarefas"

    lines: list[str] = [
        f"# Status Semanal Técnico — {d['project']} ({d['week_id']})",
        "",
        f"**Gerado em:** {d['generated_at']} · **Fonte:** {source_label} · **Janela:** últimos {d['days']} dias · **Progresso:** {len(d['done_nodes'])}/{len(d['nodes'])} {unit_label} ({d['completion_pct']}%)",
        "",
        "<!-- briefspec:checkpoint:v1 -->",
        "## Resumo Executivo Orient (30 segundos)",
        f"- **Onde estamos:** {len(d['done_nodes'])}/{len(d['nodes'])} entregas concluídas (`done`), {len(d['active_nodes'])} em andamento/prontas, {len(d['blocked_nodes'])} bloqueadas, {len(d['open_gaps'])} lacunas abertas.",
        f"- **Qualidade & FinOps:** Data Quality = `{'PASS' if dq_ok else 'FAIL'}` · FinOps Guardrails = `{'PASS' if fin_ok else 'FAIL'}` · Azure Boards Parent PBI = `{parent_pbi}`.",
        f"- **Governança do Fluxo:** {len(d['untracked_commits'])} commit(s) sem demanda/tarefa na janela · **Próximo marco:** {d['next_milestone']}",
        f"- **Memória & Aprendizados:** {len(d['decisions'])} decisão(ões) Whyloom · {len(d['learnings'])} aprendizado(s) `/dge-compound` · {len(d['commits'])} commit(s) na janela.",
        "<!-- /briefspec -->",
        "",
        f"## 1. Atividades ({source_label})",
        "",
        "| ID | Título | Status | Card Azure DevOps / Aceite |",
        "| :--- | :--- | :---: | :--- |",
    ]

    for n in d["nodes"]:
        nid = n["id"]
        if d["work_source"] == "edd-task-spec":
            acc = n.get("accepted")
            col4 = "autoaceite autorizado (done)" if acc is True else "pendente de autoaceite autorizado"
        else:
            col4 = ado_nodes.get(nid, {}).get("ado_task_id", "—")
        lines.append(f"| `{nid}` | {n.get('title', '')} | `{n.get('status', '')}` | `{col4}` |")
    if not d["nodes"]:
        lines.append("| — | Nenhum item registrado ainda | — | — |")

    dq_metrics = d["dq"].get("metrics", {}) or {}
    pre_fx_orders = int(dq_metrics.get("pre_fx_history_orders_count") or 0)
    lines += [
        "",
        "## 2. Qualidade de Dados (L2) & FinOps",
        f"- **Data Quality (`orders_contract.yaml`):** `{'PASS' if dq_ok else 'FAIL'}` — métricas: `{json.dumps(dq_metrics)}`",
        f"- **Pedidos em moeda estrangeira >730 dias fora do histórico FX (`pre_fx_history_orders_count`):** `{pre_fx_orders}` (contagem separada; faltas dentro de 730 dias reprovam o gate)",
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

    lines += [
        "",
        "## 5. Pendências de Governança — Commits sem demanda/tarefa",
        "",
    ]
    if d["untracked_commits"]:
        for uc in d["untracked_commits"]:
            files_str = ", ".join(uc.get("protected_files", []))
            lines.append(f"- ⚠️ `{uc['hash']}` ({uc['date']}) — {uc['subject']} (`{files_str}`)")
    else:
        lines.append("- Nenhum commit sem demanda/tarefa (`DEM-###`, `T-YYYYMMDD-*` ou `FLOW-WAIVER:`) na janela.")

    return "\n".join(lines) + "\n"


def render_executive_html(d: dict[str, Any]) -> str:
    esc = html.escape
    dq_ok = d["dq"].get("passed", False)
    fin_ok = d["finops"].get("passed", False)
    has_governance_gap = bool(d["untracked_commits"])
    healthy = dq_ok and fin_ok and not d["blocked_nodes"] and not has_governance_gap
    overall_color = "#3fb950" if healthy else "#f5b042"
    overall_label = "NO PRAZO • SAUDÁVEL" if healthy else "ATENÇÃO NECESSÁRIA"
    parent_pbi = d["ado_sync"].get("parent_work_item_id") or "Dry-Run (pronto p/ vincular)"
    source_badge = "Grafo DGE" if d["work_source"] == "dge-graph" else (
        "Task-Specs EDD" if d["work_source"] == "edd-task-spec" else "Sem fonte"
    )

    done_items = "".join(
        f"<li><strong>{esc(n['id'])}</strong> — {esc(n.get('title', ''))} <span class='tag ok'>Concluído</span></li>"
        for n in d["done_nodes"]
    ) or "<li>Nenhuma entrega concluída nesta janela.</li>"

    pending_items = "".join(
        f"<li><strong>{esc(n['id'])}</strong> — {esc(n.get('title', ''))} <span class='tag warn'>{esc(n.get('status', ''))}</span></li>"
        for n in (d["active_nodes"] + d["blocked_nodes"])
    ) or "<li>Nenhuma atividade pendente ou bloqueada — fila limpa!</li>"

    untracked_html = "".join(
        f"<li><code>{esc(u['hash'])}</code> ({esc(u['date'])}) — {esc(u['subject'])} <span class='tag warn'>sem ID</span></li>"
        for u in d["untracked_commits"][:6]
    ) or "<li>Zero commits fora do fluxo na janela analisada.</li>"

    decisions_html = "".join(f"<li><code>{esc(x)}</code></li>" for x in d["decisions"]) or "<li>Nenhuma nova decisão registrada.</li>"
    learnings_html = "".join(f"<li><code>{esc(x)}</code></li>" for x in d["learnings"]) or "<li>Nenhum novo aprendizado registrado.</li>"

    budgets = d["finops"].get("budgets", {})
    pre_fx_orders = int((d["dq"].get("metrics") or {}).get("pre_fx_history_orders_count") or 0)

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
    <strong>STATUS SEMANAL EXECUTIVO • {esc(d['project'])} ({esc(d['week_id'])}) • {esc(source_badge)}</strong>
    <span class="pill">{overall_label}</span>
  </header>

  <section>
    <div class="eyebrow">Resumo para Gestão • {esc(d['generated_at'])}</div>
    <h1>Andamento Semanal da Fábrica de Dados</h1>
    <p class="lead">
      Relatório gerado automaticamente a partir da verdade versionada no Git ({esc(source_badge)}, qualidade,
      FinOps e histórico de commits): zero preenchimento manual.
    </p>
    <div class="kpis">
      <div class="kpi"><div class="v">{d['completion_pct']}%</div><div class="l">Progresso Geral ({len(d['done_nodes'])}/{len(d['nodes'])} atividades concluídas)</div></div>
      <div class="kpi"><div class="v" style="color:{'#3fb950' if dq_ok else '#f5b042'}">{'OK' if dq_ok else 'ATENÇÃO'}</div><div class="l">Qualidade de Dados &amp; Reconciliação</div></div>
      <div class="kpi"><div class="v" style="color:{'#3fb950' if fin_ok else '#f5b042'}">{'OK' if fin_ok else 'ATENÇÃO'}</div><div class="l">FinOps (Teto Dev: US$ {budgets.get('max_monthly_usd_dev', '—')}/mês)</div></div>
      <div class="kpi"><div class="v" style="color:{'#3fb950' if not has_governance_gap else '#f5b042'}">{len(d['untracked_commits'])}</div><div class="l">Commits sem Demanda/Tarefa • Azure Boards: {esc(str(parent_pbi))}</div></div>
    </div>
  </section>

  <section>
    <div class="eyebrow">Entregas &amp; Pendências da Semana</div>
    <h2>O que Ficou Pronto vs. O que Vem a Seguir</h2>
    <div class="grid-2">
      <div class="card">
        <h3>Concluído ({len(d['done_nodes'])})</h3>
        <ul>{done_items}</ul>
      </div>
      <div class="card">
        <h3>Em Andamento / Aguardando Fechamento ({len(d['active_nodes']) + len(d['blocked_nodes'])})</h3>
        <ul>{pending_items}</ul>
      </div>
    </div>
  </section>

  <section>
    <div class="eyebrow">Governança, Memória &amp; FinOps</div>
    <h2>Decisões, Pendências de Fluxo &amp; Próximo Marco</h2>
    <div class="grid-2">
      <div class="card">
        <h3>Pendências de Governança (Commits sem ID)</h3>
        <ul>{untracked_html}</ul>
        <h3 style="margin-top:16px">Decisões (Whyloom) &amp; Aprendizados</h3>
        <ul>{decisions_html}{learnings_html}</ul>
      </div>
      <div class="card">
        <h3>Resumo FinOps &amp; Próximo Marco Calculado</h3>
        <ul>
          <li><strong>Centro de Custo:</strong> <code>{esc(str(d['finops'].get('cost_center', 'N/A')))}</code></li>
          <li><strong>Teto DBU Dev:</strong> {esc(str(budgets.get('max_daily_dbu_dev', '—')))} DBUs/dia (Serverless obrigatório)</li>
          <li><strong>Teto Tokens IA / Demanda:</strong> US$ {esc(str(budgets.get('max_estimated_usd_per_demand', '—')))}</li>
          <li><strong>Pedidos em moeda estrangeira &gt;730 dias sem FX (contagem separada):</strong> {pre_fx_orders} pedido(s)</li>
          <li><strong>Commits auditados na semana:</strong> {len(d['commits'])} commit(s) ({len(d['untracked_commits'])} sem ID de fluxo)</li>
          <li><strong>Próximo marco calculado:</strong> {esc(d['next_milestone'])}</li>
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
                "work_source": data["work_source"],
                "completion_pct": data["completion_pct"],
                "untracked_commits_count": len(data["untracked_commits"]),
                "next_milestone": data["next_milestone"],
                "executive_slides": str(exec_path.relative_to(root)),
                "technical_report": str(tech_path.relative_to(root)),
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
