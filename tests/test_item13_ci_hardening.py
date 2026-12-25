"""Item 13 (TDD): CI com ruff, databricks bundle validate, Docker QA, deps/task-spec fixados e pbixray no Azure Pipelines."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
IS_EDD_REPO = (REPO_ROOT / ".github" / "workflows" / "ci-edd.yml").exists()
PINNED_DEPS = ("pytest==9.1.1", "pyyaml==6.0.3", "pbixray==0.15.6", "ruff==0.17.8")
TASK_SPEC_SHA = "f02789990a71b717b6e027a608f87cba1da56546"


def test_github_ci_pins_deps_runs_ruff_dabs_and_docker():
    ci_files = list((REPO_ROOT / ".github" / "workflows").glob("ci-*.yml"))
    assert ci_files, "Workflow CI do GitHub Actions não encontrado"
    txt = "\n".join(f.read_text(encoding="utf-8") for f in ci_files)

    for dep in PINNED_DEPS:
        assert dep in txt, f"GitHub Actions precisa fixar {dep}"
    assert "ruff check src tests" in txt, "GitHub Actions precisa executar 'ruff check src tests'"
    assert "databricks bundle validate" in txt, "GitHub Actions precisa incluir 'databricks bundle validate'"
    assert "docker compose" in txt or "docker build" in txt, "GitHub Actions precisa incluir a suíte Docker QA"

    if IS_EDD_REPO:
        assert TASK_SPEC_SHA in txt, f"ci-edd.yml precisa fixar task-spec no commit {TASK_SPEC_SHA}"
        assert "git clone --depth 1 https://github.com/gustocezar/task-spec.git" not in txt, (
            "ci-edd.yml não deve usar clone flutuante (--depth 1) para task-spec"
        )
        assert "apps/cockpit" in txt, "ci-edd.yml precisa incluir os testes do cockpit EDD (apps/cockpit)"


def test_azure_pipelines_pins_deps_installs_pbixray_runs_ruff_and_docker():
    ado = (REPO_ROOT / "azure-pipelines.yml").read_text(encoding="utf-8")

    for dep in PINNED_DEPS:
        assert dep in ado, f"azure-pipelines.yml precisa fixar e instalar {dep}"
    assert "ruff check src tests" in ado, "azure-pipelines.yml precisa executar 'ruff check src tests'"
    assert "databricks bundle validate" in ado, "azure-pipelines.yml precisa incluir 'databricks bundle validate'"
    assert "docker compose" in ado or "docker build" in ado, "azure-pipelines.yml precisa incluir a suíte Docker QA"

    if IS_EDD_REPO:
        assert TASK_SPEC_SHA in ado, f"azure-pipelines.yml precisa fixar task-spec no commit {TASK_SPEC_SHA}"
        assert "git clone --depth 1 https://github.com/gustocezar/task-spec.git" not in ado, (
            "azure-pipelines.yml não deve usar clone flutuante (--depth 1) para task-spec"
        )
        assert "apps/cockpit" in ado, "azure-pipelines.yml precisa incluir os testes do cockpit EDD (apps/cockpit)"


def test_dockerfile_and_qa_script_pin_deps_gitleaks_and_ruff():
    dockerfile = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    qa_script = (REPO_ROOT / "scripts" / "docker-qa.sh").read_text(encoding="utf-8")

    for dep in PINNED_DEPS:
        assert dep in dockerfile, f"Dockerfile precisa fixar {dep}"
    assert "8.30.1" in dockerfile and "gitleaks" in dockerfile, (
        "Dockerfile precisa instalar gitleaks v8.30.1 para a suíte Docker QA"
    )
    assert "ruff check src tests" in qa_script, "scripts/docker-qa.sh precisa executar 'ruff check src tests'"


def test_ruff_check_passes_cleanly_on_src_and_tests():
    venv_ruff = REPO_ROOT / ".venv" / "bin" / "ruff"
    ruff_bin = str(venv_ruff) if venv_ruff.exists() else shutil.which("ruff")
    assert ruff_bin, "ruff deve estar instalado para validar lint"
    proc = subprocess.run(
        [ruff_bin, "check", "src", "tests"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"ruff check src tests falhou:\n{proc.stdout}\n{proc.stderr}"
