#!/usr/bin/env python3
"""Gate de Fluxo Obrigatório no CI (Rodada 4 B2 + Hardening Rodada 5 B1).

Reprova mudanças em caminhos protegidos (`src/`, `resources/`, `apps/`, `ontology/`,
`scripts/`, `.github/`, `bi/`, `databricks.yml`, `azure-pipelines.yml`) quando:
  - `git diff` / `git rev-parse` falhar (fail-closed, nunca trata erro como vazio);
  - qualquer commit individual do range não estiver vinculado a uma demanda aberta e
    com cobertura de arquivos (DGE-IF) ou Task-Spec selada com cobertura de
    `touches_paths`/`creates_paths` e assinatura válida (EDD);
  - tentar reaproveitar demanda já concluída no `base_ref` (ex.: `DEM-001` / `DEM-003`);
  - usar `FLOW-WAIVER:` solto em mensagem de commit (exige arquivo estruturado
    `FLOW-WAIVER-FILE: docs/flow-waivers/<id>.yaml` com `reason`, `owner`, `files` e `expires_on`).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any

import yaml

PROTECTED_PREFIXES = (
    "src/",
    "resources/",
    "apps/",
    "ontology/",
    "scripts/",
    ".github/",
    "bi/",
    "tests/",
    "delivery-graph/",
    ".intentwise/",
)
GOVERNANCE_META_PREFIXES = ("delivery-graph/", ".intentwise/")
PROTECTED_EXACT = {"databricks.yml", "azure-pipelines.yml"}
WAIVER_FILE_RE = re.compile(r"FLOW-WAIVER-FILE:\s*([^\s]+)", re.IGNORECASE)
DEMAND_RE = re.compile(r"\b(DEM-\d+)\b")
TASK_RE = re.compile(r"\b(T-\d{8}-[A-Za-z0-9_-]+)\b")
SIG_FORMAT_RE = re.compile(r"^hmac-sha256-v[23]:([0-9a-f]{8}):([0-9a-f]{64})$")
ASSERT_LINE_RE = re.compile(r"^[+-]\s*assert\b")
WEAK_ASSERT_ADD_RE = re.compile(r"^\+\s*(?:assert\s+True\b|@pytest\.mark\.skip\b|pytest\.skip\s*\()")


def _is_protected(path: str) -> bool:
    norm = path.strip()
    while norm.startswith("./"):
        norm = norm[2:]
    return norm in PROTECTED_EXACT or norm.startswith(PROTECTED_PREFIXES)


def _path_covered(target_file: str, declared_paths: list[str]) -> bool:
    norm_target = target_file.strip()
    while norm_target.startswith("./"):
        norm_target = norm_target[2:]
    for raw in declared_paths:
        decl = str(raw or "").strip()
        while decl.startswith("./"):
            decl = decl[2:]
        decl = decl.rstrip("/")
        if not decl:
            continue
        if norm_target == decl or norm_target.startswith(f"{decl}/"):
            return True
    return False


def _git_verify_ref(repo_root: Path, ref: str) -> bool:
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0


def _git_commits_in_range(repo_root: Path, base_ref: str, head_ref: str) -> list[str]:
    if not _git_verify_ref(repo_root, head_ref):
        raise RuntimeError(f"Referência head '{head_ref}' inexistente ou inválida no Git.")
    if base_ref:
        if not _git_verify_ref(repo_root, base_ref):
            raise RuntimeError(f"Referência base '{base_ref}' inexistente ou inválida no Git (fail-closed).")
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "rev-list", "--no-merges", "--reverse", f"{base_ref}..{head_ref}"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"git rev-list falhou para {base_ref}..{head_ref}: {proc.stderr.strip()}")
        return [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", head_ref],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git rev-parse falhou para {head_ref}: {proc.stderr.strip()}")
    return [proc.stdout.strip()]


def _detect_weakened_test_assertions(repo_root: Path, sha: str, changed_files: list[str]) -> list[dict[str, Any]]:
    """Detecta remoção ou enfraquecimento de asserções (`assert True`, `pytest.skip`, remoção de `assert`) em `tests/`."""
    test_files = [f for f in changed_files if f.startswith("tests/") and f.endswith(".py")]
    if not test_files:
        return []
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "show", "--format=", "--unified=0", sha, "--", *test_files],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return []

    findings: list[dict[str, Any]] = []
    cur_file = ""
    removed_asserts = 0
    added_asserts = 0
    weak_lines: list[str] = []

    def _flush() -> None:
        if not cur_file:
            return
        if weak_lines or removed_asserts > added_asserts:
            findings.append(
                {
                    "file": cur_file,
                    "removed_asserts": removed_asserts,
                    "added_asserts": added_asserts,
                    "weak_lines": list(weak_lines),
                }
            )

    for line in proc.stdout.splitlines():
        if line.startswith("+++ b/"):
            _flush()
            cur_file = line[6:].strip()
            removed_asserts = 0
            added_asserts = 0
            weak_lines = []
            continue
        if line.startswith("--- ") or line.startswith("+++ ") or line.startswith("@@"):
            continue
        if WEAK_ASSERT_ADD_RE.match(line):
            weak_lines.append(line[1:].strip())
        if ASSERT_LINE_RE.match(line):
            if line.startswith("-"):
                removed_asserts += 1
            elif line.startswith("+"):
                added_asserts += 1
    _flush()
    return findings


def _git_commit_details(repo_root: Path, sha: str) -> tuple[list[str], str]:
    files_proc = subprocess.run(
        ["git", "-C", str(repo_root), "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", "-m", "--first-parent", sha],
        capture_output=True,
        text=True,
        check=False,
    )
    if files_proc.returncode != 0:
        raise RuntimeError(f"git diff-tree falhou para {sha}: {files_proc.stderr.strip()}")
    msg_proc = subprocess.run(
        ["git", "-C", str(repo_root), "log", "-1", "--pretty=%B", sha],
        capture_output=True,
        text=True,
        check=False,
    )
    if msg_proc.returncode != 0:
        raise RuntimeError(f"git log falhou para {sha}: {msg_proc.stderr.strip()}")
    files = sorted({line.strip() for line in files_proc.stdout.splitlines() if line.strip()})
    return files, msg_proc.stdout


def _load_graph_at_ref(repo_root: Path, ref: str) -> dict[str, Any] | None:
    if not ref:
        return None
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "show", f"{ref}:delivery-graph/graph.json"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    try:
        data = json.loads(proc.stdout)
        return data if isinstance(data, dict) else None
    except ValueError:
        return None


def _closed_demands_in_graph(graph: dict[str, Any] | None) -> set[str]:
    if not graph:
        return set()
    req_to_dem = {
        r["id"]: (r.get("demand") or r.get("demand_id"))
        for r in graph.get("requirements", [])
        if isinstance(r, dict) and r.get("id")
    }
    statuses_by_dem: dict[str, list[str]] = {}
    for node in graph.get("nodes", []):
        if not isinstance(node, dict):
            continue
        req_ids = node.get("requirement_ids") or node.get("requirements") or []
        dem_id = next((req_to_dem.get(rid) for rid in req_ids if req_to_dem.get(rid)), None)
        if dem_id:
            statuses_by_dem.setdefault(dem_id, []).append(str(node.get("status") or "").lower())
    return {
        dem_id
        for dem_id, st_list in statuses_by_dem.items()
        if st_list and all(st in {"done", "done-waived"} for st in st_list)
    }


def _parse_task_frontmatter(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    try:
        data = yaml.safe_load(parts[1])
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, yaml.YAMLError):
        return {}


def _validate_structured_waiver(
    repo_root: Path,
    commit_msg: str,
    protected_changed: list[str],
) -> tuple[bool, dict[str, Any] | None, str]:
    m = WAIVER_FILE_RE.search(commit_msg or "")
    if not m:
        return False, None, ""
    rel_path = m.group(1).strip().strip("'\"`.,;)")
    waiver_path = (repo_root / rel_path).resolve()
    waivers_root = (repo_root / "docs" / "flow-waivers").resolve()
    try:
        waiver_path.relative_to(waivers_root)
    except ValueError:
        return False, None, f"Arquivo de exceção deve ficar em docs/flow-waivers/: '{rel_path}'"
    if not waiver_path.exists():
        return False, None, f"Arquivo de exceção ausente: '{rel_path}'"
    try:
        doc = yaml.safe_load(waiver_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        return False, None, f"YAML inválido em '{rel_path}': {exc}"
    if not isinstance(doc, dict):
        return False, None, f"Arquivo de exceção '{rel_path}' deve ser um objeto YAML."

    reason = str(doc.get("reason") or "").strip()
    owner = str(doc.get("owner") or "").strip()
    expires_raw = str(doc.get("expires_on") or "").strip()
    declared_files = doc.get("files") if isinstance(doc.get("files"), list) else []

    if len(reason) < 12:
        return False, None, f"Waiver '{rel_path}' exige 'reason' detalhado (>= 12 chars)."
    if not owner:
        return False, None, f"Waiver '{rel_path}' exige 'owner' responsável."
    if not declared_files:
        return False, None, f"Waiver '{rel_path}' exige lista explícita de 'files'."
    try:
        exp_date = date.fromisoformat(expires_raw[:10])
    except ValueError:
        return False, None, f"Waiver '{rel_path}' exige 'expires_on' no formato YYYY-MM-DD."
    if exp_date < date.today():
        return False, None, f"Waiver '{rel_path}' expirado em {exp_date.isoformat()}."

    uncovered = [f for f in protected_changed if not _path_covered(f, [str(x) for x in declared_files])]
    if uncovered:
        return False, None, f"Waiver '{rel_path}' não cobre todos os arquivos protegidos alterados: {uncovered}"

    return True, {"file": rel_path, "reason": reason, "owner": owner, "expires_on": exp_date.isoformat()}, "structured_flow_waiver"


def _check_dge_governance(
    repo_root: Path,
    protected_changed: list[str],
    all_changed: list[str],
    commit_msg: str,
    explicit_demand_id: str = "",
    closed_at_base: set[str] | None = None,
) -> tuple[bool, list[str], str]:
    graph_path = repo_root / "delivery-graph" / "graph.json"
    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    demands = {d["id"]: d for d in graph.get("demands", []) if isinstance(d, dict) and d.get("id")}
    closed_base = closed_at_base or set()

    candidates: set[str] = set()
    if explicit_demand_id:
        candidates.add(explicit_demand_id.strip())
    candidates.update(DEMAND_RE.findall(commit_msg))
    for f in all_changed:
        candidates.update(DEMAND_RE.findall(f))

    contracts_by_dem: dict[str, list[str]] = {}
    for sub in ("ready", "completed"):
        d = repo_root / ".intentwise" / sub
        if d.exists():
            for md in d.glob("*.md"):
                txt = md.read_text(encoding="utf-8", errors="ignore")
                if re.search(r"^Status:\s*(APPROVED|VERIFIED)\b", txt, re.MULTILINE):
                    for dem_ref in DEMAND_RE.findall(txt):
                        contracts_by_dem.setdefault(dem_ref, []).append(txt)

    req_to_dem = {
        r["id"]: (r.get("demand") or r.get("demand_id"))
        for r in graph.get("requirements", [])
        if isinstance(r, dict) and r.get("id")
    }
    nodes_text_by_dem: dict[str, str] = {}
    for node in graph.get("nodes", []):
        if not isinstance(node, dict):
            continue
        req_ids = node.get("requirement_ids") or node.get("requirements") or []
        dem_id = next((req_to_dem.get(rid) for rid in req_ids if req_to_dem.get(rid)), None)
        if dem_id:
            nodes_text_by_dem[dem_id] = nodes_text_by_dem.get(dem_id, "") + " " + json.dumps(node, ensure_ascii=False)

    only_governance_meta = bool(protected_changed) and all(
        pf.startswith(GOVERNANCE_META_PREFIXES) for pf in protected_changed
    )
    non_meta_protected = [pf for pf in protected_changed if not pf.startswith(GOVERNANCE_META_PREFIXES)]

    valid_demands: list[str] = []
    rejection_reasons: list[str] = []
    for dem_id in sorted(candidates):
        dem = demands.get(dem_id)
        if not dem:
            rejection_reasons.append(f"{dem_id}: demanda inexistente no graph.json")
            continue
        if "[RETROATIVO]" in str(dem.get("title", "")).upper():
            rejection_reasons.append(f"{dem_id}: demanda retroativa não autoriza novas mudanças")
            continue
        if dem_id in closed_base:
            rejection_reasons.append(f"{dem_id}: demanda já estava concluída no base_ref (abra nova demanda)")
            continue
        dem_contracts = contracts_by_dem.get(dem_id) or []
        if not dem_contracts:
            # Permite apenas o commit pré-código que registra a demanda aberta + contrato DRAFT antes da aprovação
            if only_governance_meta:
                valid_demands.append(dem_id)
                continue
            rejection_reasons.append(f"{dem_id}: sem contrato APPROVED/VERIFIED em .intentwise/{{ready,completed}}/")
            continue

        # Verificar cobertura de arquivos/escopo no contrato ou nós da demanda
        corpus = "\n".join(dem_contracts) + "\n" + json.dumps(dem, ensure_ascii=False) + "\n" + nodes_text_by_dem.get(dem_id, "")
        uncovered = []
        for pf in non_meta_protected:
            base = Path(pf).name
            top_dir = pf.split("/", 1)[0]
            parent_dir = str(Path(pf).parent)
            if pf not in corpus and base not in corpus and parent_dir not in corpus and f"{top_dir}/" not in corpus:
                uncovered.append(pf)
        if uncovered:
            rejection_reasons.append(f"{dem_id}: escopo do contrato/grafo não referencia {uncovered}")
            continue

        valid_demands.append(dem_id)

    if valid_demands:
        return True, valid_demands, "approved_dge_demand_and_contract"
    detail = "; ".join(rejection_reasons) if rejection_reasons else "sem DEM-### aberta com contrato APPROVED/VERIFIED"
    return (
        False,
        sorted(candidates),
        f"Mudança em arquivos protegidos reprovada no DGE-IF: {detail}.",
    )


def _signature_looks_valid(sig: str) -> bool:
    m = SIG_FORMAT_RE.fullmatch(sig.strip())
    if not m:
        return False
    digest = m.group(2)
    # Rejeita assinaturas zeradas ou triviais/fabricadas
    return len(set(digest)) >= 6


def _verify_taskspec_cli(repo_root: Path, spec_path: Path) -> tuple[bool, str]:
    cli = repo_root / "bin" / "taskspec"
    if not cli.exists():
        return True, "no_local_cli"
    proc = subprocess.run(
        [str(cli), "validate", "--no-state", str(spec_path)],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    if proc.returncode != 0:
        return False, f"taskspec validate falhou: {out.strip()[-300:]}"
    if "HMAC mismatch" in out or "Tier 3" in out:
        return False, f"Assinatura HMAC inválida (Tier 3) em {spec_path.name}"
    has_key = bool(os.environ.get("TASKSPEC_SIGNING_KEY")) or (repo_root / ".git" / "info" / "taskspec-signing-key").exists()
    if has_key and "OK(Tier 1)" not in out:
        return False, f"Chave HMAC disponível mas {spec_path.name} não passou Tier 1: {out.strip()[-200:]}"
    return True, "cli_verified"


def _check_edd_governance(
    repo_root: Path,
    protected_changed: list[str],
    all_changed: list[str],
    commit_msg: str,
    explicit_task_id: str = "",
) -> tuple[bool, list[str], str]:
    tasks_dir = repo_root / "tasks"
    all_specs: dict[str, tuple[Path, dict[str, Any]]] = {}
    if tasks_dir.exists():
        for p in list(tasks_dir.glob("T-*.md")) + list((tasks_dir / "done").glob("T-*.md")):
            fm = _parse_task_frontmatter(p)
            tid = str(fm.get("id") or p.stem)
            all_specs[tid] = (p, fm)

    candidates: set[str] = set()
    if explicit_task_id:
        candidates.add(explicit_task_id.strip())
    candidates.update(TASK_RE.findall(commit_msg))
    for f in all_changed:
        candidates.update(TASK_RE.findall(f))

    valid_specs: list[tuple[str, list[str]]] = []
    rejection_reasons: list[str] = []
    for tid in sorted(candidates):
        entry = all_specs.get(tid)
        if not entry:
            rejection_reasons.append(f"{tid}: Task-Spec inexistente em tasks/")
            continue
        spec_path, fm = entry
        if fm.get("signed_off") is not True:
            rejection_reasons.append(f"{tid}: signed_off != true")
            continue
        sig = str(fm.get("signed_off_sig") or "")
        if not _signature_looks_valid(sig):
            rejection_reasons.append(f"{tid}: signed_off_sig ausente, malformada ou zerada/fabricada")
            continue
        cli_ok, cli_reason = _verify_taskspec_cli(repo_root, spec_path)
        if not cli_ok:
            rejection_reasons.append(f"{tid}: {cli_reason}")
            continue
        declared = [str(x) for x in ((fm.get("touches_paths") or []) + (fm.get("creates_paths") or []))]
        valid_specs.append((tid, declared))

    if not valid_specs:
        detail = "; ".join(rejection_reasons) if rejection_reasons else "sem Task-Spec T-* válida e selada"
        return False, sorted(candidates), f"Mudança em arquivos protegidos reprovada no EDD: {detail}."

    all_declared = [p for _, paths in valid_specs for p in paths]
    uncovered = [f for f in protected_changed if not _path_covered(f, all_declared)]
    if uncovered:
        return (
            False,
            [tid for tid, _ in valid_specs],
            f"Escopo insuficiente: Task-Spec(s) {[tid for tid, _ in valid_specs]} não declaram {uncovered} em touches_paths/creates_paths.",
        )

    return True, [tid for tid, _ in valid_specs], "sealed_edd_taskspec"


def evaluate_flow_gate(
    repo_root: Path,
    changed_files: list[str],
    commit_msg: str = "",
    demand_id: str = "",
    task_id: str = "",
    closed_at_base: set[str] | None = None,
) -> dict[str, Any]:
    protected_changed = sorted({f for f in changed_files if _is_protected(f)})
    if not protected_changed:
        return {
            "ok": True,
            "waived": False,
            "protected_files_changed": [],
            "reason": "no_protected_files_changed",
        }

    waiver_ok, waiver_meta, waiver_err = _validate_structured_waiver(repo_root, commit_msg, protected_changed)
    if waiver_ok and waiver_meta is not None:
        return {
            "ok": True,
            "waived": True,
            "waiver": waiver_meta,
            "protected_files_changed": protected_changed,
            "reason": "structured_flow_waiver",
        }
    if waiver_err:
        return {
            "ok": False,
            "waived": False,
            "protected_files_changed": protected_changed,
            "matched_ids": [],
            "reason": waiver_err,
        }

    is_dge = (repo_root / "delivery-graph" / "graph.json").exists()
    if is_dge:
        ok, ids, reason = _check_dge_governance(
            repo_root,
            protected_changed,
            changed_files,
            commit_msg,
            explicit_demand_id=demand_id,
            closed_at_base=closed_at_base,
        )
        mode = "dge-if"
    else:
        ok, ids, reason = _check_edd_governance(
            repo_root,
            protected_changed,
            changed_files,
            commit_msg,
            explicit_task_id=task_id,
        )
        mode = "edd-converge"

    return {
        "ok": ok,
        "mode": mode,
        "waived": False,
        "protected_files_changed": protected_changed,
        "matched_ids": ids,
        "reason": reason,
    }


def evaluate_commit_range(
    repo_root: Path,
    base_ref: str,
    head_ref: str,
    demand_id: str = "",
    task_id: str = "",
) -> dict[str, Any]:
    try:
        commits = _git_commits_in_range(repo_root, base_ref, head_ref)
    except RuntimeError as exc:
        return {
            "ok": False,
            "waived": False,
            "protected_files_changed": [],
            "matched_ids": [],
            "commits_checked": 0,
            "reason": str(exc),
        }

    base_graph = _load_graph_at_ref(repo_root, base_ref) if base_ref else None
    closed_at_base = _closed_demands_in_graph(base_graph)

    all_protected: set[str] = set()
    all_matched: set[str] = set()
    failures: list[dict[str, Any]] = []
    waived_any = False
    mode = "dge-if" if (repo_root / "delivery-graph" / "graph.json").exists() else "edd-converge"

    for sha in commits:
        try:
            files, msg = _git_commit_details(repo_root, sha)
        except RuntimeError as exc:
            return {
                "ok": False,
                "mode": mode,
                "waived": False,
                "protected_files_changed": sorted(all_protected),
                "matched_ids": sorted(all_matched),
                "commits_checked": len(commits),
                "reason": str(exc),
            }
        res = evaluate_flow_gate(
            repo_root,
            files,
            commit_msg=msg,
            demand_id=demand_id,
            task_id=task_id,
            closed_at_base=closed_at_base,
        )
        all_protected.update(res.get("protected_files_changed") or [])
        all_matched.update(res.get("matched_ids") or [])
        if res.get("waived"):
            waived_any = True
        if not res["ok"]:
            weak = _detect_weakened_test_assertions(repo_root, sha, files)
            entry: dict[str, Any] = {
                "commit": sha[:12],
                "subject": (msg.splitlines()[0] if msg.strip() else ""),
                "protected_files_changed": res.get("protected_files_changed") or [],
                "reason": res.get("reason"),
            }
            if weak:
                entry["weakened_assertions"] = weak
            failures.append(entry)

    if failures:
        return {
            "ok": False,
            "mode": mode,
            "waived": waived_any,
            "commits_checked": len(commits),
            "protected_files_changed": sorted(all_protected),
            "matched_ids": sorted(all_matched),
            "failed_commits": failures,
            "reason": f"{len(failures)} commit(s) reprovado(s) no gate de fluxo.",
        }

    return {
        "ok": True,
        "mode": mode,
        "waived": waived_any,
        "commits_checked": len(commits),
        "protected_files_changed": sorted(all_protected),
        "matched_ids": sorted(all_matched),
        "reason": "no_protected_files_changed" if not all_protected else ("approved_dge_demand_and_contract" if mode == "dge-if" else "sealed_edd_taskspec"),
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
    if args.changed_files is not None:
        res = evaluate_flow_gate(
            root,
            args.changed_files,
            commit_msg=args.commit_message or "",
            demand_id=args.demand_id,
            task_id=args.task_id,
        )
    else:
        res = evaluate_commit_range(
            root,
            base_ref=args.base_ref,
            head_ref=args.head_ref,
            demand_id=args.demand_id,
            task_id=args.task_id,
        )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
