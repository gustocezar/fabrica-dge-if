"""Privacy & Test-Safety Gate (TDD): bloqueia URLs/IDs reais de workspace, e-mail pessoal e caminhos locais no repo."""

from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

# Padrões proibidos construídos dinamicamente para o próprio teste nunca conter literais sensíveis
FORBIDDEN_PATTERNS: list[tuple[str, str]] = [
    ("Real Databricks workspace host", "dbc-" + "15c48c79-7aa2"),
    ("Real SQL Warehouse ID", "5f010b83" + "96e591fb"),
    ("Real Databricks App workspace ID", "74746459" + "27052439"),
    ("Real Genie Space ID", "01f1fedb" + "17aa127bbec913882df6b7d7"),
    ("Personal email address", "gustocezar" + "@gmail.com"),
    ("Local developer home path", "/Users/" + "augustosilva"),
]

SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", ".ruff_cache", ".engines", ".databricks"}


def _iter_repo_files() -> list[Path]:
    if (REPO_ROOT / ".git").exists():
        proc = subprocess.run(
            ["git", "ls-files"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        return [REPO_ROOT / rel for rel in proc.stdout.splitlines() if (REPO_ROOT / rel).is_file()]
    files: list[Path] = []
    for p in REPO_ROOT.rglob("*"):
        if p.is_file() and not any(part in SKIP_DIRS for part in p.relative_to(REPO_ROOT).parts):
            files.append(p)
    return files


def test_no_private_workspace_ids_emails_or_local_paths_in_tracked_files():
    violations: list[str] = []
    for path in _iter_repo_files():
        rel = path.relative_to(REPO_ROOT).as_posix()
        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for label, needle in FORBIDDEN_PATTERNS:
            if needle in content:
                violations.append(f"{rel}: contém {label}")

    assert not violations, "Dados privados/ambiente encontrados em arquivos rastreados:\n" + "\n".join(violations)
