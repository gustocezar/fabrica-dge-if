#!/usr/bin/env python3
"""P0.4 — Preflight Operacional (Windows/Linux/macOS): bloqueia raiz Git ampla e separa pré-requisitos de erro de código."""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def _detect_git_root(project_dir: Path) -> Path | None:
    proc = subprocess.run(
        ["git", "-C", str(project_dir), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    return Path(proc.stdout.strip()).resolve()


def run_preflight(
    *,
    project_dir: Path,
    home_dir: Path | None = None,
    required_paths: list[str] | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    proj = project_dir.resolve()
    home = (home_dir or Path.home()).resolve()
    git_root = _detect_git_root(proj)

    error_codes: list[str] = []
    warnings: list[str] = []
    missing_prerequisites: list[dict[str, str]] = []

    git_root_safe = True
    if git_root is None:
        git_root_safe = False
        error_codes.append("NO_GIT_REPO")
        missing_prerequisites.append({"item": "git_repository", "reason": "Diretório não pertence a um repositório Git."})
    elif git_root == home or git_root == home.parent:
        git_root_safe = False
        error_codes.append("UNSAFE_GIT_ROOT")
        missing_prerequisites.append(
            {
                "item": "git_root",
                "reason": (
                    f"Raiz Git detectada ({git_root}) é igual ao diretório home/pai do usuário; "
                    "nunca execute 'git add .' nesta raiz. Inicialize ou abra o repositório dedicado do projeto."
                ),
            }
        )
    elif git_root != proj and proj.is_relative_to(git_root):
        warnings.append(f"Subdiretório dentro de raiz Git maior ({git_root}); use 'git -C' e caminhos explícitos.")

    for rel in required_paths or []:
        candidate = proj / rel
        if not candidate.exists():
            error_codes.append("MISSING_PREREQUISITE")
            missing_prerequisites.append({"item": rel, "reason": f"Caminho obrigatório ausente: {rel}"})

    pbixray_installed = importlib.util.find_spec("pbixray") is not None
    if not pbixray_installed:
        warnings.append("pbixray ausente: extração lossless de .pbit funciona normalmente; .pbix binário usará modo layout+M.")

    py_ok = sys.version_info >= (3, 11)
    if not py_ok:
        error_codes.append("PYTHON_VERSION_TOO_OLD")
        missing_prerequisites.append({"item": "python>=3.11", "reason": f"Python {platform.python_version()} < 3.11."})

    node_bin = shutil.which("node")
    if not node_bin:
        warnings.append("Node.js não encontrado no PATH (opcional para scripts Python; necessário para Portal/Cockpit).")

    ok = len(error_codes) == 0
    failure_category = "none" if ok else ("unsafe_git_root" if not git_root_safe else "missing_prerequisite")

    return {
        "ok": ok,
        "offline_mode": offline,
        "failure_category": failure_category,
        "error_codes": sorted(set(error_codes)),
        "platform": platform.system(),
        "python_version": platform.python_version(),
        "stdout_encoding": sys.stdout.encoding or "utf-8",
        "pbixray_installed": pbixray_installed,
        "node_available": bool(node_bin),
        "project_dir": str(proj),
        "git_root": str(git_root) if git_root else None,
        "git_root_safe": git_root_safe,
        "missing_prerequisites": missing_prerequisites,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Operational preflight check (Git root safety, encoding, prerequisites).")
    parser.add_argument("--project-dir", default=".", help="Target project directory")
    parser.add_argument("--home-dir", default="", help="Optional override of home directory for deterministic testing")
    parser.add_argument("--require-path", action="append", default=[], help="Relative path required in project-dir")
    parser.add_argument("--offline", action="store_true", help="Run strictly offline without cloud checks")
    args = parser.parse_args(argv)

    result = run_preflight(
        project_dir=Path(args.project_dir),
        home_dir=Path(args.home_dir) if args.home_dir else None,
        required_paths=args.require_path,
        offline=args.offline,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
