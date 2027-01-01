#!/usr/bin/env python3
"""Gate de Prontidão de Release EDD & Auditoria de Integridade de Aceite (Rodada 5 B3 + Rodada 6 B1).

Modelo adotado (Opção 1 — Mantenedor Único):
  - Autoaceite autorizado pelo proprietário/mantenedor após revisão explícita dos evals e diffs;
    o agente implementador NUNCA executa `taskspec accept`.
  - Quando `accepted_by == signed_off_by`, o aceite é contabilizado explicitamente como
    `authorized_self_acceptance` (nunca disfarçado de "aceite independente").
  - Integridade obrigatória no CI (`--integrity-only` em PRs/push e modo completo em tags):
      * Todo `accepted_commit` citado DEVE existir no histórico Git (`git cat-file -e <sha>^{commit}`);
      * `accepted_at` NÃO pode ser anterior a `signed_off_at`;
      * Quando `accepted_commit` é informado, `accepted_at` NÃO pode ser anterior ao timestamp do commit.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

CRITICAL_PRIORITIES = {"P0", "P1"}
CRITICAL_SEVERITIES = {"financial-critical", "security", "bugfix"}


def _parse_frontmatter(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    data = yaml.safe_load(parts[1])
    return data if isinstance(data, dict) else {}


def _parse_iso_dt(raw: Any) -> datetime | None:
    if isinstance(raw, datetime):
        return raw if raw.tzinfo else raw.replace(tzinfo=UTC)
    s = str(raw or "").strip()
    if not s or s.lower() == "(none)":
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        return None


def _git_commit_info(repo_root: Path, sha: str) -> tuple[bool, datetime | None]:
    if not (repo_root / ".git").exists():
        return True, None
    check = subprocess.run(
        ["git", "-C", str(repo_root), "cat-file", "-e", f"{sha}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if check.returncode != 0:
        return False, None
    ts_proc = subprocess.run(
        ["git", "-C", str(repo_root), "show", "-s", "--format=%cI", sha],
        capture_output=True,
        text=True,
        check=False,
    )
    return True, _parse_iso_dt(ts_proc.stdout.strip()) if ts_proc.returncode == 0 else None


def evaluate_release_readiness(repo_root: Path, *, integrity_only: bool = False) -> dict[str, Any]:
    tasks_dir = repo_root / "tasks"
    all_specs = sorted(tasks_dir.glob("T-*.md")) if tasks_dir.exists() else []
    done_specs = sorted((tasks_dir / "done").glob("T-*.md")) if (tasks_dir / "done").exists() else []

    unaccepted: list[dict[str, Any]] = []
    blocking: list[dict[str, Any]] = []
    integrity_errors: list[dict[str, Any]] = []
    accepted_count = 0
    authorized_self_acceptance_count = 0
    independent_reviewer_count = 0

    for spec in [*all_specs, *done_specs]:
        fm = _parse_frontmatter(spec)
        tid = str(fm.get("id") or spec.stem)
        rel_path = spec.relative_to(repo_root).as_posix()
        is_accepted = fm.get("accepted") is True
        if is_accepted:
            accepted_count += 1
            signed_by = str(fm.get("signed_off_by") or "").strip()
            accepted_by = str(fm.get("accepted_by") or "").strip()
            if signed_by and accepted_by and signed_by == accepted_by:
                authorized_self_acceptance_count += 1
            elif accepted_by:
                independent_reviewer_count += 1

            signed_at = _parse_iso_dt(fm.get("signed_off_at"))
            accepted_at = _parse_iso_dt(fm.get("accepted_at"))
            if signed_at is not None and accepted_at is not None and accepted_at < signed_at:
                integrity_errors.append(
                    {
                        "id": tid,
                        "path": rel_path,
                        "code": "ACCEPTED_BEFORE_SIGNED_OFF",
                        "message": f"accepted_at ({accepted_at.isoformat()}) antecede signed_off_at ({signed_at.isoformat()}).",
                    }
                )

            cited_commit = str(fm.get("accepted_commit") or fm.get("accepted_sha") or "").strip()
            if cited_commit and cited_commit.lower() != "(none)":
                exists, commit_dt = _git_commit_info(repo_root, cited_commit)
                if not exists:
                    integrity_errors.append(
                        {
                            "id": tid,
                            "path": rel_path,
                            "code": "NONEXISTENT_ACCEPTED_COMMIT",
                            "message": f"accepted_commit '{cited_commit}' não existe no histórico Git.",
                        }
                    )
                elif commit_dt is not None and accepted_at is not None and accepted_at < commit_dt:
                    integrity_errors.append(
                        {
                            "id": tid,
                            "path": rel_path,
                            "code": "ACCEPTED_BEFORE_COMMIT",
                            "message": (
                                f"accepted_at ({accepted_at.isoformat()}) antecede o commit citado "
                                f"'{cited_commit}' ({commit_dt.isoformat()})."
                            ),
                        }
                    )
            continue

        priority = str(fm.get("priority") or "").upper()
        severity = str(fm.get("severity") or "").lower()
        is_critical = priority in CRITICAL_PRIORITIES or severity in CRITICAL_SEVERITIES
        entry = {
            "id": tid,
            "path": rel_path,
            "title": str(fm.get("title") or ""),
            "status": str(fm.get("status") or ""),
            "priority": priority or "unspecified",
            "severity": severity or "unspecified",
            "critical": is_critical,
            "touches_paths": list(fm.get("touches_paths") or []),
            "creates_paths": list(fm.get("creates_paths") or []),
            "source_action_item": str(fm.get("source_action_item") or ""),
            "accept_command": f"./bin/taskspec accept --stamp {rel_path}",
        }
        unaccepted.append(entry)
        if is_critical:
            blocking.append(entry)

    is_ok = (len(integrity_errors) == 0) if integrity_only else (len(blocking) == 0 and len(integrity_errors) == 0)
    return {
        "ok": is_ok,
        "integrity_only": integrity_only,
        "acceptance_model": "single_maintainer_authorized_self_acceptance",
        "total_specs": len(all_specs) + len(done_specs),
        "accepted_count": accepted_count,
        "authorized_self_acceptance_count": authorized_self_acceptance_count,
        "independent_reviewer_count": independent_reviewer_count,
        "all_unaccepted_count": len(unaccepted),
        "blocking_unaccepted_count": len(blocking),
        "integrity_errors": integrity_errors,
        "blocking_tasks": blocking,
        "all_unaccepted_tasks": unaccepted,
    }


def render_reviewer_summary(report: dict[str, Any]) -> str:
    lines = [
        "# Pacote de Revisão — Task-Specs EDD Pendentes de Autoaceite Autorizado (Mantenedor Único)",
        "",
        (
            f"- **Total de Task-Specs:** `{report['total_specs']}` | "
            f"**Aceitas:** `{report['accepted_count']}` "
            f"(`autoaceite autorizado`: `{report['authorized_self_acceptance_count']}`, "
            f"`revisor distinto`: `{report['independent_reviewer_count']}`) | "
            f"**Pendentes:** `{report['all_unaccepted_count']}` | "
            f"**Bloqueantes p/ nova tag:** `{report['blocking_unaccepted_count']}` | "
            f"**Erros de integridade:** `{len(report['integrity_errors'])}`"
        ),
        "- **Modelo de Governança (Opção 1 — Mantenedor Único):** o repositório adota **autoaceite autorizado** pelo proprietário após revisão manual de diffs/evals (não há afirmação de segunda pessoa distinta). O agente implementador **NUNCA** executa `taskspec accept`.",
        "- **Gate de CI & Tag:** `python3 scripts/check-edd-release-readiness.py --repo-root . --integrity-only` roda no CI validando existência de commits citados e cronologia; o corte de tag exige `blocking_unaccepted_count == 0` e `integrity_errors == []`.",
        "",
        "## Tarefas Pendentes para Revisão & Autoaceite Autorizado",
        "",
        "| Task-Spec | Prioridade / Severidade | Escopo (`touches` / `creates`) | Comando de Verificação & Aceite |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for item in report["all_unaccepted_tasks"]:
        scope = ", ".join(f"`{p}`" for p in [*item["touches_paths"], *item["creates_paths"]]) or "—"
        lines.append(
            f"| **`{item['id']}`**<br>{item['title']} | `{item['priority']}` / `{item['severity']}` | {scope} | `./bin/taskspec run {item['path']}`<br>`{item['accept_command']}` |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check EDD acceptance integrity and release readiness")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument(
        "--integrity-only",
        action="store_true",
        help="Validate commit existence and timestamp integrity on accepted specs without blocking draft PRs for pending specs",
    )
    parser.add_argument("--generate-review-doc", default="", help="Optional path to write reviewer markdown summary")
    args = parser.parse_args(argv)

    root = Path(args.repo_root).resolve()
    report = evaluate_release_readiness(root, integrity_only=args.integrity_only)
    if args.generate_review_doc:
        out_path = Path(args.generate_review_doc)
        if not out_path.is_absolute():
            out_path = root / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(render_reviewer_summary(report), encoding="utf-8")

    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
