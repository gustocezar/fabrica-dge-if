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
TOOL_NAMES = {"pytest", "ruff", "databricks", "tsc", "vite", "dge", "whyloom", "gitleaks", "node", "docker"}
FORBIDDEN_PYTEST_FLAGS = {
    "--collect-only",
    "--co",
    "--version",
    "-V",
    "--help",
    "-h",
    "--fixtures",
    "--markers",
    "-k",
    "--deselect",
    "--ignore",
    "--ignore-glob",
}
FORBIDDEN_PYTEST_FLAG_PREFIXES = ("--deselect=", "--ignore=", "--ignore-glob=", "-k=")
PYTEST_PASSED_RE = re.compile(r"\b[1-9]\d*\s+passed\b")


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


def _extract_invocation_details(
    tokens: list[str],
    *,
    allow_inline_c: bool,
    validation_tokens: set[str],
) -> tuple[bool, set[str], set[str], str]:
    """Extrai (ok, invoked_tools, arg_tokens, error) exigindo executável real e bloqueando flags de bypass no pytest."""
    invoked_tools: set[str] = set()
    arg_tokens: set[str] = set()
    for seg in _split_shell_segments(tokens):
        clean = _strip_env_prefix(seg)
        if not clean:
            continue
        exe = Path(clean[0]).name.lower()
        if exe in TRIVIAL_COMMANDS:
            return False, set(), set(), f"Comando trivial/no-op proibido: '{' '.join(clean)}'"
        if exe in SHELL_WRAPPERS:
            c_idx = next(
                (i for i, t in enumerate(clean[1:], start=1) if t == "-c" or (t.startswith("-") and not t.startswith("--") and "c" in t)),
                -1,
            )
            if c_idx != -1:
                if c_idx + 1 >= len(clean):
                    return False, set(), set(), f"Invocação shell vazia: '{' '.join(clean)}'"
                inner_raw = " ".join(clean[c_idx + 1 :])
                _, inner_toks = _normalize_cmd(inner_raw)
                ok_in, in_tools, in_args, err_in = _extract_invocation_details(
                    inner_toks, allow_inline_c=allow_inline_c, validation_tokens=validation_tokens
                )
                if not ok_in:
                    return False, set(), set(), err_in
                invoked_tools.update(in_tools)
                arg_tokens.update(in_args)
                continue
        if exe in INLINE_WRAPPERS and ("-c" in clean or "-e" in clean):
            if not allow_inline_c:
                return (
                    False,
                    set(),
                    set(),
                    f"Execução inline via '{exe} -c/-e' não pode satisfazer validação estruturada: '{' '.join(clean)}'",
                )
            invoked_tools.add(exe)
            continue

        seg_tool = exe
        invoked_tools.add(exe)
        args_start = 1
        # `python -m pytest ...` -> ferramenta invocada é `pytest`
        if exe in {"python", "python3"} or exe.startswith("python3."):
            if len(clean) >= 3 and clean[1] == "-m":
                mod_name = clean[2].lower()
                invoked_tools.add(mod_name)
                seg_tool = mod_name
                args_start = 3
        elif exe in {"npx", "uv"}:
            idx = 1
            while idx < len(clean) and clean[idx].startswith("-"):
                idx += 1
            if idx < len(clean):
                sub = Path(clean[idx]).name.lower()
                if sub == "run" and idx + 1 < len(clean):
                    sub = Path(clean[idx + 1]).name.lower()
                    args_start = idx + 2
                else:
                    args_start = idx + 1
                invoked_tools.add(sub)
                seg_tool = sub

        # Se a ferramenta invocada é `pytest`, recusar flags que impedem execução ou reduzem testes
        if seg_tool == "pytest":
            for tok in clean[args_start:]:
                if (
                    tok in FORBIDDEN_PYTEST_FLAGS
                    or tok.startswith(FORBIDDEN_PYTEST_FLAG_PREFIXES)
                ) and tok not in validation_tokens:
                    return (
                        False,
                        set(),
                        set(),
                        f"Opção proibida em prova pytest (não executa ou reduz testes): '{tok}' em '{' '.join(clean)}'",
                    )

        for tok in clean[args_start:]:
            if tok.startswith("-"):
                continue
            low = tok.lower()
            arg_tokens.add(low)
            arg_tokens.add(Path(low).name)
    return True, invoked_tools, arg_tokens, "ok"


def _command_matches_validation(validation_spec: str, cmd_str: str, cmd_tokens: list[str]) -> tuple[bool, str]:
    if _is_trivial_noop(cmd_str, cmd_tokens):
        return False, f"Comando trivial/no-op proibido: '{cmd_str}'"

    _, val_tokens = _normalize_cmd(validation_spec)
    val_allows_inline = any(t in {"-c", "-e"} for t in val_tokens)
    ok_inv, invoked_tools, arg_tokens, inv_err = _extract_invocation_details(
        cmd_tokens, allow_inline_c=val_allows_inline, validation_tokens=set(val_tokens)
    )
    if not ok_inv:
        return False, inv_err

    req_markers = _extract_required_markers(validation_spec)
    if val_allows_inline:
        # Quando a própria validação exigida é um comando `-c`, exige correspondência exata do comando
        if cmd_str.strip() != validation_spec.strip():
            return False, f"Comando inline '{cmd_str}' diverge exatamente da validação '{validation_spec}'"
        return True, "ok"

    # Ferramentas exigidas (ex.: pytest, ruff, tsc, vite, dge) DEVEM ser executáveis realmente invocados,
    # nunca apenas argumentos de outro comando (como `ls pytest tests/test_x.py`)
    required_tools = sorted(m for m in req_markers if m in TOOL_NAMES)
    missing_tools = [t for t in required_tools if t not in invoked_tools]
    if missing_tools:
        return (
            False,
            f"Executável exigido {missing_tools} não foi invocado em '{cmd_str}' (executáveis reais: {sorted(invoked_tools)})",
        )

    all_tokens = invoked_tools | arg_tokens
    missing = [m for m in sorted(req_markers) if m not in all_tokens and Path(m).name not in all_tokens]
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
            combined_outputs: list[str] = []
            has_artifact_output = False
            latest_raw_cmd: Any = None
            latest_cmd_str = ""
            latest_item_id = None
            has_trivial = False
            for item in matched_items:
                raw_cmd = item.get("command")
                art_rel = item.get("artifact")
                if art_rel:
                    art_path = evd_dir / str(art_rel)
                    if art_path.exists():
                        try:
                            art_doc = json.loads(art_path.read_text(encoding="utf-8"))
                            if not raw_cmd:
                                raw_cmd = art_doc.get("command")
                            if "stdout" in art_doc or "stderr" in art_doc:
                                has_artifact_output = True
                                combined_outputs.append(
                                    f"{art_doc.get('stdout') or ''}\n{art_doc.get('stderr') or ''}"
                                )
                        except (OSError, ValueError):
                            if not raw_cmd:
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

            requires_pytest = "pytest" in _extract_required_markers(str(val))
            if requires_pytest and has_artifact_output and not rerun:
                all_out = "\n".join(combined_outputs)
                if not PYTEST_PASSED_RE.search(all_out):
                    violations.append(
                        {
                            "node": node_id,
                            "demand": dem_id,
                            "evidence_id": latest_item_id,
                            "validation": val,
                            "command": joined_cmd,
                            "reason": "Saída gravada do pytest não comprova ao menos 1 teste aprovado ('N passed').",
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
                elif requires_pytest and not PYTEST_PASSED_RE.search(f"{proc.stdout}\n{proc.stderr}"):
                    violations.append(
                        {
                            "node": node_id,
                            "demand": dem_id,
                            "evidence_id": latest_item_id,
                            "command": latest_cmd_str,
                            "reason": "Reexecução do pytest não retornou ao menos 1 teste aprovado ('N passed').",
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
