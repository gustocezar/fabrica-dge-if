"""Item 6 (TDD): scan-secrets.sh deve detectar GitHub/AWS/senha sem cortar regex no '|', e CI deve bloquear via gitleaks fixado."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCAN_SCRIPT = REPO_ROOT / ".github" / "hooks" / "secrets-scanner" / "scan-secrets.sh"


def _init_temp_repo_with_fake_secrets(tmp_path: Path) -> Path:
    """Cria repositório Git temporário com segredos sintéticos montados dinamicamente (nunca gravados no repo real)."""
    repo = tmp_path / "secret_target_repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    (repo / "README.md").write_text("# clean\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)

    # Segredos sintéticos montados por concatenação em runtime (zero literais no código de teste)
    gh_fake = "ghp_" + ("AbCdEf123456" * 3)
    aws_fake = "AKIA" + "IOSFODNN7EXAMPL9"
    pwd_fake = "SuperSecret" + "CorpPass2026!"

    (repo / "leaked.env").write_text(
        f"GITHUB_TOKEN={gh_fake}\n"
        f"AWS_ACCESS_KEY_ID={aws_fake}\n"
        f'db_password = "{pwd_fake}"\n',
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "leaked.env"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "add synthetic secrets in tmp repo"], cwd=repo, check=True)
    return repo


def test_local_scan_secrets_detects_github_aws_and_password_without_pipe_truncation(tmp_path: Path):
    repo = _init_temp_repo_with_fake_secrets(tmp_path)
    # Simula working tree com o arquivo modificado/novo para scan-secrets.sh
    (repo / "leaked_untracked_mod.py").write_text((repo / "leaked.env").read_text(encoding="utf-8"), encoding="utf-8")
    subprocess.run(["git", "add", "leaked_untracked_mod.py"], cwd=repo, check=True)

    env = {**os.environ, "SECRETS_SCAN_BASE_REF": "HEAD~1", "SECRETS_SCAN_QUIET": "0"}
    proc = subprocess.run(["bash", str(SCAN_SCRIPT)], cwd=repo, env=env, capture_output=True, text=True, check=False)
    # Hook local continua informativo por padrão (exit 0)
    assert proc.returncode == 0
    stderr = proc.stderr
    assert "GitHub Personal Access Token" in stderr, f"GitHub PAT não detectado!\nSTDERR:\n{stderr}"
    assert "AWS Access Key ID" in stderr, f"AWS Access Key não detectada (bug IFS='|')!\nSTDERR:\n{stderr}"
    assert "Hardcoded credential" in stderr, f"Senha hardcoded não detectada (bug IFS='|')!\nSTDERR:\n{stderr}"


def test_ci_workflows_use_pinned_gitleaks_with_full_history_and_gitleaks_blocks_temp_repo(tmp_path: Path):
    ci_files = list((REPO_ROOT / ".github" / "workflows").glob("ci-*.yml"))
    assert ci_files, "Workflow CI não encontrado"
    for wf in ci_files:
        txt = wf.read_text(encoding="utf-8")
        assert "fetch-depth: 0" in txt, f"{wf.name} precisa de checkout com fetch-depth: 0"
        assert "gitleaks" in txt.lower(), f"{wf.name} precisa rodar gitleaks"
        assert "8.30.1" in txt, f"{wf.name} precisa fixar a versão do gitleaks (8.30.1)"

    ado = (REPO_ROOT / "azure-pipelines.yml").read_text(encoding="utf-8")
    assert "fetchDepth: 0" in ado, "azure-pipelines.yml precisa de checkout com fetchDepth: 0"
    assert "gitleaks" in ado.lower() and "8.30.1" in ado, "azure-pipelines.yml precisa rodar gitleaks com versão fixa 8.30.1"

    gitleaks_bin = shutil.which("gitleaks") or str(Path.home() / ".local" / "bin" / "gitleaks")
    assert Path(gitleaks_bin).exists(), "Binário gitleaks deve estar disponível para validar o comando do CI"

    repo = _init_temp_repo_with_fake_secrets(tmp_path)
    proc = subprocess.run(
        [gitleaks_bin, "detect", "--source", str(repo), "--redact", "--exit-code", "1"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0, f"gitleaks não bloqueou segredos falsos!\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
