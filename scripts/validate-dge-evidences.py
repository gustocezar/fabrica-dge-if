#!/usr/bin/env python3
"""Auditor de Integridade de Evidências DGE (Rodada 4 — B3).

Impede que provas vazias (ex.: `echo ok` marcando `pytest -v` como satisfeito)
fechem nós do Delivery Graph:
  1. Confere que o comando gravado no artefato NÃO é um no-op trivial (`echo`, `true`, `printf`, `:`);
  2. Confere correspondência semântica entre a validação exigida pelo nó e o comando realmente executado;
  3. Com `--rerun`, reexecuta os comandos gravados e reprova se qualquer um falhar.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

TRIVIAL_COMMANDS = {"echo", "true", "printf", ":"}
STOP_WORDS = {
    "env",
    "bash",
    "sh",
    "python",
    "python3",
    "npx",
    "npm",
    "run",
    "exec",
    "-m",
    "-q",
    "-v",
    "-c",
    "--no-install",
    "&&",
    "||",
    ";",
}


def _normalize_cmd(raw: Any) -> tuple[str, list[str]]:
    if isinstance(raw, list):
        tokens = [str(t) for t in raw]
        return " ".join(tokens), tokens
    s = str(raw or "").strip()
    if not s:
        return "", []
    try:
        tokens = shlex.split(s)
    except ValueError:
        tokens = s.split()
    return s, tokens


def _is_trivial_noop(cmd_str: str, tokens: list[str]) -> bool:
    if not tokens:
        return True
    idx = 0
    while idx < len(tokens) and (tokens[idx] == "env" or "=" in tokens[idx]):
        idx += 1
    if idx >= len(tokens):
        return True
    exe = Path(tokens[idx]).name.lower()
    if exe in TRIVIAL_COMMANDS:
        return True
    # Detecta `sh -c "echo ok"` / `bash -c "true"`
    if exe in {"sh", "bash", "zsh"} and "-c" in tokens[idx:]:
        c_idx = tokens.index("-c", idx)
        if c_idx + 1 < len(tokens):
            inner_str, inner_toks = _normalize_cmd(tokens[c_idx + 1])
            return _is_trivial_noop(inner_str, inner_toks)
    return False


def _extract_required_markers(validation_spec: str) -> set[str]:
    """Extrai ferramentas e alvos-chave da especificação de validação (ex.: pytest, scripts/*.py, tests/*.py, tsc, vite)."""
    markers: set[str] = set()
    for tok in re.findall(r"[A-Za-z0-9_./-]+", validation_spec):
        low = tok.lower()
        if low in STOP_WORDS or "=" in tok or tok.startswith("-"):
            continue
        if (
            low in {"pytest", "ruff", "databricks", "tsc", "vite", "dge", "whyloom", "gitleaks", "node", "docker"}
            or low.endswith((".py", ".sh", ".mjs", ".ts", ".yaml", ".yml", ".json"))
            or "/" in tok
        ):
            markers.add(Path(low).name if "/" in low and not low.startswith(("tests/", "scripts/", "src/", "apps/")) else low)
    return markers


INLINE_WRAPPERS = {"python", "python3", "node", "perl", "ruby"}
SHELL_WRAPPERS = {"sh", "bash", "zsh"}


def _strip_env_prefix(tokens: list[str]) -> list[str]:
    idx = 0
    while idx < len(tokens) and (tokens[idx] == "env" or "=" in tokens[idx]):
        idx += 1
    return tokens[idx:]


def _split_shell_segments(tokens: list[str]) -> list[list[str]]:
    segments: list[list[str]] = []
    cur: list[str] = []
    for tok in tokens:
        if tok in {"&&", "||", ";"}:
            if cur:
                segments.append(cur)
                cur = []
        else:
            cur.append(tok)
    if cur:
        segments.append(cur)
    return segments


def _extract_invocation_tokens(tokens: list[str], *, allow_inline_c: bool) -> tuple[bool, set[str], str]:
    """Extrai apenas tokens reais de invocação (executável, módulo `-m` e argumentos de arquivo),
    bloqueando wrappers inline como `python3 -c 'print("pytest ...")'` quando a validação exige comando real."""
    collected: set[str] = set()
    for seg in _split_shell_segments(tokens):
        clean = _strip_env_prefix(seg)
        if not clean:
            continue
        exe = Path(clean[0]).name.lower()
        if exe in TRIVIAL_COMMANDS:
            return False, set(), f"Comando trivial/no-op proibido: '{' '.join(clean)}'"
        if exe in SHELL_WRAPPERS and "-c" in clean:
            c_idx = clean.index("-c")
            if c_idx + 1 >= len(clean):
                return False, set(), f"Invocação shell vazia: '{' '.join(clean)}'"
            _, inner_toks = _normalize_cmd(clean[c_idx + 1])
            ok_in, in_set, err_in = _extract_invocation_tokens(inner_toks, allow_inline_c=allow_inline_c)
            if not ok_in:
                return False, set(), err_in
            collected.update(in_set)
            continue
        if exe in INLINE_WRAPPERS and ("-c" in clean or "-e" in clean):
            if not allow_inline_c:
                return (
                    False,
                    set(),
                    f"Execução inline via '{exe} -c/-e' não pode satisfazer validação estruturada: '{' '.join(clean)}'",
                )
            collected.add(exe)
            continue

        collected.add(exe)
        for tok in clean[1:]:
            if tok.startswith("-"):
                continue
            low = tok.lower()
            collected.add(low)
            collected.add(Path(low).name)
    return True, collected, "ok"


def _command_matches_validation(validation_spec: str, cmd_str: str, cmd_tokens: list[str]) -> tuple[bool, str]:
    if _is_trivial_noop(cmd_str, cmd_tokens):
        return False, f"Comando trivial/no-op proibido: '{cmd_str}'"

    _, val_tokens = _normalize_cmd(validation_spec)
    val_allows_inline = any(t in {"-c", "-e"} for t in val_tokens)
    ok_inv, inv_tokens, inv_err = _extract_invocation_tokens(cmd_tokens, allow_inline_c=val_allows_inline)
    if not ok_inv:
        return False, inv_err

    req_markers = _extract_required_markers(validation_spec)
    if val_allows_inline:
        # Quando a própria validação exigida é um comando `-c`, exige correspondência exata do comando
        if cmd_str.strip() != validation_spec.strip():
            return False, f"Comando inline '{cmd_str}' diverge exatamente da validação '{validation_spec}'"
        return True, "ok"

    missing = [m for m in sorted(req_markers) if m not in inv_tokens and Path(m).name not in inv_tokens]
    if missing:
        return (
            False,
            f"Comando gravado '{cmd_str}' não invoca os alvos exigidos por '{validation_spec}' (faltando: {missing})",
        )
    return True, "ok"


def _resolve_rerun_command(raw_cmd: Any, cmd_str: str, repo_root: Path) -> tuple[list[str] | str, bool]:
    """Resolve `.venv/bin/python` to current `sys.executable` when running on CI without `.venv`."""
    has_venv_py = (repo_root / ".venv" / "bin" / "python").exists()
    py_exec = sys.executable

    def _subst(token: str) -> str:
        if has_venv_py:
            return token
        return re.sub(r"(^|[\s'\"=])\.venv/bin/python(?=$|[\s'\"])", lambda m: f"{m.group(1)}{py_exec}", token)

    if isinstance(raw_cmd, list):
        return [_subst(str(t)) for t in raw_cmd], False
    return _subst(cmd_str), True


def validate_dge_evidences(
    repo_root: Path,
    *,
    rerun: bool = False,
    demand_filter: set[str] | None = None,
    legacy_demands: set[str] | None = None,
) -> dict[str, Any]:
    graph_path = repo_root / "delivery-graph" / "graph.json"
    if not graph_path.exists():
        return {"ok": True, "skipped": True, "reason": "no_delivery_graph", "checked_nodes": 0, "rerun_count": 0, "violations": []}

    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    req_to_demand = {
        r["id"]: (r.get("demand") or r.get("demand_id"))
        for r in graph.get("requirements", [])
        if isinstance(r, dict) and r.get("id")
    }

    violations: list[dict[str, Any]] = []
    checked_nodes = 0
    rerun_count = 0
    legacy_set = legacy_demands or set()

    for node in graph.get("nodes", []):
        if node.get("status") != "done":
            continue
        node_id = node["id"]
        req_ids = node.get("requirement_ids") or node.get("requirements") or []
        dem_id = next((req_to_demand.get(rid) for rid in req_ids if req_to_demand.get(rid)), None)
        if demand_filter and dem_id not in demand_filter:
            continue
        checked_nodes += 1
        raw_val = node.get("validation")
        if isinstance(raw_val, dict):
            validations = list(raw_val.get("required") or [])
            evd_rel = raw_val.get("evidence_path")
        elif isinstance(raw_val, list):
            validations = list(raw_val)
            evd_rel = None
        else:
            validations = []
            evd_rel = None
        if not validations:
            continue

        if evd_rel:
            evd_file = repo_root / str(evd_rel) / "evidence.json"
        else:
            evd_file = repo_root / "delivery-graph" / "demands" / str(dem_id) / "evidence" / node_id / "evidence.json"
        if not evd_file.exists():
            violations.append({"node": node_id, "demand": dem_id, "reason": f"evidence.json ausente: {evd_file}"})
            continue

        evd_doc = json.loads(evd_file.read_text(encoding="utf-8"))
        items = evd_doc.get("items") or []
        evd_dir = evd_file.parent

        for val in validations:
            matched_items = [it for it in items if str(it.get("satisfies") or "") == str(val)]
            if not matched_items:
                violations.append({"node": node_id, "demand": dem_id, "validation": val, "reason": "Nenhuma evidência declara satisfies para esta validação"})
                continue

            combined_cmds: list[str] = []
            latest_raw_cmd: Any = None
            latest_cmd_str = ""
            latest_item_id = None
            has_trivial = False
            for item in matched_items:
                raw_cmd = item.get("command")
                art_rel = item.get("artifact")
                if not raw_cmd and art_rel:
                    art_path = evd_dir / str(art_rel)
                    if art_path.exists():
                        try:
                            art_doc = json.loads(art_path.read_text(encoding="utf-8"))
                            raw_cmd = art_doc.get("command")
                        except (OSError, ValueError):
                            raw_cmd = ""
                cmd_str, cmd_tokens = _normalize_cmd(raw_cmd)
                if cmd_str:
                    if _is_trivial_noop(cmd_str, cmd_tokens):
                        has_trivial = True
                    combined_cmds.append(cmd_str)
                    latest_raw_cmd = raw_cmd
                    latest_cmd_str = cmd_str
                    latest_item_id = item.get("id")

            if has_trivial:
                violations.append(
                    {
                        "node": node_id,
                        "demand": dem_id,
                        "evidence_id": latest_item_id,
                        "validation": val,
                        "command": latest_cmd_str,
                        "reason": f"Comando trivial/no-op proibido: '{latest_cmd_str}'",
                    }
                )
                continue

            if dem_id in legacy_set:
                continue

            joined_cmd = " && ".join(combined_cmds)
            _, joined_tokens = _normalize_cmd(joined_cmd)
            ok_match, reason = _command_matches_validation(str(val), joined_cmd, joined_tokens)
            if not ok_match:
                violations.append(
                    {
                        "node": node_id,
                        "demand": dem_id,
                        "evidence_id": latest_item_id,
                        "validation": val,
                        "command": joined_cmd,
                        "reason": reason,
                    }
                )
                continue

            if rerun and latest_cmd_str:
                rerun_count += 1
                exec_cmd, use_shell = _resolve_rerun_command(latest_raw_cmd, latest_cmd_str, repo_root)
                proc = subprocess.run(exec_cmd, cwd=str(repo_root), shell=use_shell, capture_output=True, text=True, check=False)
                if proc.returncode != 0:
                    violations.append(
                        {
                            "node": node_id,
                            "demand": dem_id,
                            "evidence_id": latest_item_id,
                            "command": latest_cmd_str,
                            "reason": f"Reexecução falhou com código {proc.returncode}",
                            "stderr": (proc.stderr or proc.stdout)[-400:],
                        }
                    )

    return {
        "ok": len(violations) == 0,
        "skipped": False,
        "checked_nodes": checked_nodes,
        "rerun_count": rerun_count,
        "violations": violations,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit DGE node evidences against required validations")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--rerun", action="store_true", help="Re-execute recorded evidence commands")
    parser.add_argument("--demands", nargs="*", default=None, help="Optional filter of demand IDs (e.g. DEM-003 DEM-005)")
    parser.add_argument(
        "--allow-legacy-demands",
        nargs="*",
        default=None,
        help="Historical demands checked only for non-trivial commands (still rejects echo ok)",
    )
    args = parser.parse_args(argv)

    res = validate_dge_evidences(
        Path(args.repo_root).resolve(),
        rerun=args.rerun,
        demand_filter=set(args.demands) if args.demands else None,
        legacy_demands=set(args.allow_legacy_demands) if args.allow_legacy_demands else None,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
