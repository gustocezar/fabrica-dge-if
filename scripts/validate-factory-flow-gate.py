#!/usr/bin/env python3
"""Gate de Fluxo Obrigatório no CI (Rodada 4 — B2).

Reprova mudanças em `src/`, `resources/`, `apps/` ou `ontology/` que não estejam
vinculadas a uma demanda/contrato aprovado (DGE-IF) ou Task-Spec válida e selada (EDD),
salvo exceção explícita com justificativa (`FLOW-WAIVER: <motivo>`).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

PROTECTED_PREFIXES = ("src/", "resources/", "apps/", "ontology/")
WAIVER_RE = re.compile(r"FLOW-WAIVER:\s*(.+)", re.IGNORECASE)
DEMAND_RE = re.compile(r"\b(DEM-\d+)\b")
TASK_RE = re.compile(r"\b(T-\d{8}-[A-Za-z0-9_-]+)\b")


def _git_changed_files(repo_root: Path, base_ref: str, head_ref: str) -> list[str]:
    if base_ref:
        cmd = ["git", "-C", str(repo_root), "diff", "--name-only", f"{base_ref}...{head_ref}"]
    else:
        cmd = ["git", "-C", str(repo_root), "diff-tree", "--no-commit-id", "--name-only", "-r", head_ref]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def _git_commit_messages(repo_root: Path, base_ref: str, head_ref: str) -> str:
    rev = f"{base_ref}..{head_ref}" if base_ref else "-1"
    args = ["git", "-C", str(repo_root), "log", "--pretty=%B", rev] if base_ref else ["git", "-C", str(repo_root), "log", "-1", "--pretty=%B", head_ref]
    proc = subprocess.run(args, capture_output=True, text=True, check=False)
    return proc.stdout if proc.returncode == 0 else ""


def _parse_task_frontmatter(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    try:
        import yaml

        data = yaml.safe_load(parts[1])
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, yaml.YAMLError):
        return {}


def _check_dge_governance(
    repo_root: Path,
    changed_files: list[str],
    commit_msg: str,
    explicit_demand_id: str = "",
) -> tuple[bool, list[str], str]:
    graph_path = repo_root / "delivery-graph" / "graph.json"
    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    demands = {d["id"]: d for d in graph.get("demands", []) if isinstance(d, dict) and d.get("id")}

    candidates: set[str] = set()
    if explicit_demand_id:
        candidates.add(explicit_demand_id.strip())
    candidates.update(DEMAND_RE.findall(commit_msg))
    for f in changed_files:
        candidates.update(DEMAND_RE.findall(f))

    # Map contracts approved/verified in .intentwise/{ready,completed}
    approved_contracts: list[str] = []
    for sub in ("ready", "completed"):
        d = repo_root / ".intentwise" / sub
        if d.exists():
            for md in d.glob("*.md"):
                txt = md.read_text(encoding="utf-8", errors="ignore")
                if re.search(r"^Status:\s*(APPROVED|VERIFIED)\b", txt, re.MULTILINE):
                    approved_contracts.append(txt)

    valid_demands: list[str] = []
    for dem_id in sorted(candidates):
        dem = demands.get(dem_id)
        if not dem:
            continue
        if "[RETROATIVO]" in str(dem.get("title", "")).upper():
            continue
        if any(dem_id in c_txt for c_txt in approved_contracts):
            valid_demands.append(dem_id)

    if valid_demands:
        return True, valid_demands, "approved_dge_demand_and_contract"
    return (
        False,
        sorted(candidates),
        "Mudança em arquivos protegidos sem DEM-### existente e contrato APPROVED/VERIFIED em .intentwise/{ready,completed}/ (ou FLOW-WAIVER:).",
    )


def _check_edd_governance(
    repo_root: Path,
    changed_files: list[str],
    commit_msg: str,
    explicit_task_id: str = "",
) -> tuple[bool, list[str], str]:
    tasks_dir = repo_root / "tasks"
    all_specs: dict[str, tuple[Path, dict[str, Any]]] = {}
    for p in list(tasks_dir.glob("T-*.md")) + list((tasks_dir / "done").glob("T-*.md")):
        fm = _parse_task_frontmatter(p)
        tid = str(fm.get("id") or p.stem)
        all_specs[tid] = (p, fm)

    candidates: set[str] = set()
    if explicit_task_id:
        candidates.add(explicit_task_id.strip())
    candidates.update(TASK_RE.findall(commit_msg))
    for f in changed_files:
        candidates.update(TASK_RE.findall(f))

    protected = [f for f in changed_files if f.startswith(PROTECTED_PREFIXES)]

    # Também aceita Task-Specs seladas cujos touches_paths/creates_paths cobrem os arquivos alterados
    valid_tasks: list[str] = []
    for tid in sorted(candidates):
        entry = all_specs.get(tid)
        if not entry:
            continue
        _path, fm = entry
        if fm.get("signed_off") is True and str(fm.get("signed_off_sig") or "").startswith("hmac-sha256-v2:"):
            valid_tasks.append(tid)

    if not valid_tasks and protected and not explicit_task_id and not candidates:
        # Só aceita matching implícito por paths quando o commit explicitamente referencia r4/task ou alterou tasks/
        changed_tasks = [f for f in changed_files if f.startswith("tasks/")]
        if changed_tasks:
            for tid, (_p, fm) in all_specs.items():
                if fm.get("signed_off") is True and str(fm.get("signed_off_sig") or "").startswith("hmac-sha256-v2:"):
                    declared = set((fm.get("touches_paths") or []) + (fm.get("creates_paths") or []))
                    if declared.intersection(protected):
                        valid_tasks.append(tid)

    if valid_tasks:
        return True, sorted(set(valid_tasks)), "sealed_edd_taskspec"
    return (
        False,
        sorted(candidates),
        "Mudança em arquivos protegidos sem Task-Spec válida e selada (signed_off: true + HMAC) em tasks/ (ou FLOW-WAIVER:).",
    )


def evaluate_flow_gate(
    repo_root: Path,
    changed_files: list[str],
    commit_msg: str = "",
    demand_id: str = "",
    task_id: str = "",
) -> dict[str, Any]:
    protected_changed = sorted({f for f in changed_files if f.startswith(PROTECTED_PREFIXES)})
    if not protected_changed:
        return {
            "ok": True,
            "waived": False,
            "protected_files_changed": [],
            "reason": "no_protected_files_changed",
        }

    m_waiver = WAIVER_RE.search(commit_msg or "")
    if m_waiver and len(m_waiver.group(1).strip()) >= 8:
        return {
            "ok": True,
            "waived": True,
            "waiver_reason": m_waiver.group(1).strip(),
            "protected_files_changed": protected_changed,
            "reason": "explicit_flow_waiver",
        }

    is_dge = (repo_root / "delivery-graph" / "graph.json").exists()
    if is_dge:
        ok, ids, reason = _check_dge_governance(repo_root, changed_files, commit_msg, explicit_demand_id=demand_id)
        mode = "dge-if"
    else:
        ok, ids, reason = _check_edd_governance(repo_root, changed_files, commit_msg, explicit_task_id=task_id)
        mode = "edd-converge"

    return {
        "ok": ok,
        "mode": mode,
        "waived": False,
        "protected_files_changed": protected_changed,
        "matched_ids": ids,
        "reason": reason,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate factory workflow governance gate on protected code paths")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--base-ref", default="")
    parser.add_argument("--head-ref", default="HEAD")
    parser.add_argument("--changed-files", nargs="*", default=None)
    parser.add_argument("--commit-message", default=None)
    parser.add_argument("--demand-id", default="")
    parser.add_argument("--task-id", default="")
    args = parser.parse_args(argv)

    root = Path(args.repo_root).resolve()
    files = args.changed_files if args.changed_files is not None else _git_changed_files(root, args.base_ref, args.head_ref)
    msg = args.commit_message if args.commit_message is not None else _git_commit_messages(root, args.base_ref, args.head_ref)

    res = evaluate_flow_gate(root, files, commit_msg=msg, demand_id=args.demand_id, task_id=args.task_id)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
