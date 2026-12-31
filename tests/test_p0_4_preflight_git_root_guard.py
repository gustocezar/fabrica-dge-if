"""Bloco 1 — P0.4 (TDD): Preflight operacional bloqueia raiz Git ampla (UNSAFE_GIT_ROOT) e separa pré-requisitos de erro de código."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PREFLIGHT_SCRIPT = REPO_ROOT / "scripts" / "preflight-check.py"


def _run_preflight(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(PREFLIGHT_SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    payload = json.loads(proc.stdout)
    return proc.returncode, payload


def test_p0_4_preflight_passes_on_current_repo_in_offline_mode(tmp_path: Path) -> None:
    assert PREFLIGHT_SCRIPT.is_file(), "scripts/preflight-check.py ausente"
    if (REPO_ROOT / ".git").exists():
        target_dir = REPO_ROOT
        extra_args: list[str] = []
    else:
        # Em containers Docker QA onde .dockerignore omite .git/, usa um repositório isolado limpo
        target_dir = tmp_path / "clean_repo_docker"
        target_dir.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=target_dir, check=True)
        extra_args = ["--home-dir", str(tmp_path)]

    rc, data = _run_preflight("--project-dir", str(target_dir), *extra_args, "--offline")
    assert rc == 0, f"Preflight offline deveria passar em repositório Git isolado: {data}"
    assert data["ok"] is True
    assert data["git_root_safe"] is True
    assert data["missing_prerequisites"] == []
    assert data["offline_mode"] is True


def test_p0_4_preflight_blocks_when_git_root_is_user_home_directory(tmp_path: Path) -> None:
    fake_home = tmp_path / "fake_home"
    nested_project = fake_home / "Documents" / "projects" / "bi_migration"
    nested_project.mkdir(parents=True)

    # Inicializa um repo Git diretamente na pasta HOME simulada (erro real de campo!)
    subprocess.run(["git", "init", "-q"], cwd=fake_home, check=True)

    rc, data = _run_preflight(
        "--project-dir",
        str(nested_project),
        "--home-dir",
        str(fake_home),
        "--offline",
    )
    assert rc != 0, "Preflight DEVE bloquear quando a raiz Git é o diretório home do usuário"
    assert data["ok"] is False
    assert data["git_root_safe"] is False
    assert "UNSAFE_GIT_ROOT" in data["error_codes"]


def test_p0_4_preflight_classifies_missing_required_files_as_prerequisite_not_code_error(tmp_path: Path) -> None:
    proj = tmp_path / "clean_proj"
    proj.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=proj, check=True)

    rc, data = _run_preflight(
        "--project-dir",
        str(proj),
        "--home-dir",
        str(tmp_path),
        "--require-path",
        "catalog/rules.yml",
        "--require-path",
        "bi/report.pbip",
        "--offline",
    )
    assert rc != 0
    assert data["ok"] is False
    assert data["git_root_safe"] is True
    assert len(data["missing_prerequisites"]) == 2
    assert data["failure_category"] == "missing_prerequisite"
