"""Rodada 5 — B1 (TDD):
Endurece `scripts/validate-factory-flow-gate.py` fechando os 6 bypasses comprovados na auditoria:
  1. Reprova mudança citando demanda já concluída no base_ref (ex.: DEM-001 ou DEM-003).
  2. EDD: reprova Task-Spec cujo escopo (`touches_paths`/`creates_paths`) não cobre o arquivo alterado.
  3. EDD: reprova Task-Spec com assinatura inventada/zerada (`hmac-sha256-v2:fake:0000...`).
  4. Reprova (fail-closed) quando o commit base não existe (`git diff` falha).
  5. Protege também `scripts/`, `databricks.yml`, `.github/`, `bi/` e `azure-pipelines.yml`.
  6. Verifica cada commit individualmente (não apenas o conjunto agregado) e exige arquivo
     estruturado de exceção (`FLOW-WAIVER-FILE: docs/flow-waivers/<id>.yaml`) com motivo,
     responsável, arquivos e prazo (`expires_on`) válido — recusando `FLOW-WAIVER:` solto.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FLOW_GATE = REPO_ROOT / "scripts" / "validate-factory-flow-gate.py"


def _run_gate(repo: Path, *extra_args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(FLOW_GATE), "--repo-root", str(repo), *extra_args],
        capture_output=True,
        text=True,
        check=False,
    )
    payload = json.loads(proc.stdout) if proc.stdout.strip() else {"raw_stderr": proc.stderr}
    return proc.returncode, payload


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def _init_git_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "ci-test@corp-platform.internal")
    _git(repo, "config", "user.name", "CI Test")
    return repo


def test_b1_nonexistent_base_ref_fails_closed() -> None:
    rc, payload = _run_gate(
        REPO_ROOT,
        "--base-ref",
        "deadbeefdeadbeefdeadbeefdeadbeefdeadbeef",
        "--head-ref",
        "HEAD",
    )
    assert rc != 0, f"Base ref inexistente deveria reprovar (fail-closed): {payload}"
    assert payload["ok"] is False


@pytest.mark.parametrize(
    "protected_path",
    [
        "scripts/new_tool.py",
        "databricks.yml",
        ".github/workflows/ci-dge-if.yml",
        "bi/orders_executive/model.tmdl",
    ],
)
def test_b1_protects_scripts_databricks_yml_github_and_bi(protected_path: str) -> None:
    rc, payload = _run_gate(
        REPO_ROOT,
        "--changed-files",
        protected_path,
        "--commit-message",
        "chore: silent unreviewed edit",
    )
    assert rc != 0, f"Caminho crítico {protected_path} deveria ser bloqueado sem demanda/tarefa: {payload}"
    assert payload["ok"] is False
    assert protected_path in payload["protected_files_changed"]


def test_b1_rejects_bare_flow_waiver_and_requires_structured_waiver_file(tmp_path: Path) -> None:
    # 1. Bare FLOW-WAIVER: deve ser recusado
    rc_bare, payload_bare = _run_gate(
        REPO_ROOT,
        "--changed-files",
        "src/databricks_factory/quality/dq_runner.py",
        "--commit-message",
        "hotfix: bypass FLOW-WAIVER: qualquer coisa aqui",
    )
    assert rc_bare != 0, f"FLOW-WAIVER solto na mensagem de commit deveria ser recusado: {payload_bare}"

    # 2. Arquivo de waiver estruturado válido é aceito apenas para os arquivos declarados e dentro do prazo
    repo = _init_git_repo(tmp_path)
    (repo / "src").mkdir()
    (repo / "src" / "a.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "docs" / "flow-waivers").mkdir(parents=True)
    valid_until = (date.today() + timedelta(days=5)).isoformat()
    waiver_file = repo / "docs" / "flow-waivers" / "W-20261228-01.yaml"
    waiver_file.write_text(
        f"reason: Emergency hotfix approved during production incident\n"
        f"owner: data-platform-leads\n"
        f"expires_on: '{valid_until}'\n"
        f"files:\n"
        f"  - src/a.py\n",
        encoding="utf-8",
    )
    rc_ok, payload_ok = _run_gate(
        repo,
        "--changed-files",
        "src/a.py",
        "--commit-message",
        "hotfix: emergency fix FLOW-WAIVER-FILE: docs/flow-waivers/W-20261228-01.yaml",
    )
    assert rc_ok == 0 and payload_ok["ok"] is True and payload_ok["waived"] is True, payload_ok

    # Arquivo NÃO listado no waiver deve reprovar
    rc_extra, payload_extra = _run_gate(
        repo,
        "--changed-files",
        "src/a.py",
        "src/b.py",
        "--commit-message",
        "hotfix: extra file FLOW-WAIVER-FILE: docs/flow-waivers/W-20261228-01.yaml",
    )
    assert rc_extra != 0, f"Waiver não pode cobrir arquivo fora da lista: {payload_extra}"

    # Waiver expirado deve reprovar
    expired_day = (date.today() - timedelta(days=1)).isoformat()
    waiver_file.write_text(
        f"reason: Expired emergency waiver\n"
        f"owner: data-platform-leads\n"
        f"expires_on: '{expired_day}'\n"
        f"files:\n"
        f"  - src/a.py\n",
        encoding="utf-8",
    )
    rc_exp, payload_exp = _run_gate(
        repo,
        "--changed-files",
        "src/a.py",
        "--commit-message",
        "hotfix: expired FLOW-WAIVER-FILE: docs/flow-waivers/W-20261228-01.yaml",
    )
    assert rc_exp != 0, f"Waiver expirado deveria reprovar: {payload_exp}"


def test_b1_dge_rejects_already_closed_demand_and_untagged_commit_in_range(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    (repo / "delivery-graph").mkdir()
    (repo / ".intentwise" / "completed").mkdir(parents=True)
    (repo / "src").mkdir()

    graph = {
        "demands": [{"id": "DEM-001", "title": "Demanda antiga concluida"}],
        "requirements": [{"id": "REQ-001", "demand_id": "DEM-001"}],
        "nodes": [{"id": "NODE-001", "status": "done", "requirement_ids": ["REQ-001"]}],
    }
    (repo / "delivery-graph" / "graph.json").write_text(json.dumps(graph), encoding="utf-8")
    (repo / ".intentwise" / "completed" / "IW-001.md").write_text(
        "Status: VERIFIED\nDEM-001\n", encoding="utf-8"
    )
    (repo / "src" / "app.py").write_text("v = 1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "chore: base with closed DEM-001")
    base_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

    # Novo commit tentando reaproveitar DEM-001 já concluída no base_ref -> deve reprovar!
    (repo / "src" / "app.py").write_text("v = 2\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-m", "fix(DEM-001): sneak change under closed demand")

    rc, payload = _run_gate(repo, "--base-ref", base_sha, "--head-ref", "HEAD")
    assert rc != 0, f"Demanda já concluída no base_ref deveria ser recusada: {payload}"

    # Agora abrir DEM-002 (com nó ready) e fazer 2 commits: 1 com DEM-002 e 1 SEM ID -> verificação por commit deve reprovar!
    graph["demands"].append({"id": "DEM-002", "title": "Demanda aberta"})
    graph["requirements"].append({"id": "REQ-002", "demand_id": "DEM-002"})
    graph["nodes"].append({"id": "NODE-002", "status": "ready", "requirement_ids": ["REQ-002"]})
    (repo / "delivery-graph" / "graph.json").write_text(json.dumps(graph), encoding="utf-8")
    (repo / ".intentwise" / "ready").mkdir(parents=True)
    (repo / ".intentwise" / "ready" / "IW-002.md").write_text(
        "Status: APPROVED\nDEM-002\n`src/app.py`\n", encoding="utf-8"
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "chore(DEM-002): open DEM-002")
    base2 = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

    (repo / "src" / "app.py").write_text("v = 3\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-m", "fix(DEM-002): valid commit")

    (repo / "src" / "sneaky.py").write_text("v = 999\n", encoding="utf-8")
    _git(repo, "add", "src/sneaky.py")
    _git(repo, "commit", "-m", "fix: sneaky commit without demand ID")

    rc2, payload2 = _run_gate(repo, "--base-ref", base2, "--head-ref", "HEAD")
    assert rc2 != 0, f"Commit sem ID dentro do range deveria reprovar na checagem por commit: {payload2}"


def test_b1_edd_rejects_wrong_scope_taskspec_and_fabricated_signature(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    (repo / "tasks").mkdir()
    (repo / "src").mkdir()
    (repo / "docs").mkdir()

    # 1. Task-Spec de slides com assinatura de formato válido (não zerada), tentando alterar src/novo.py -> reprovar por escopo!
    (repo / "tasks" / "T-20261228-slides-only.md").write_text(
        "---\n"
        "id: T-20261228-slides-only\n"
        "status: ready\n"
        "touches_paths:\n"
        "  - docs/architecture/05-visao-executiva.html\n"
        "creates_paths: []\n"
        "signed_off: true\n"
        "signed_off_sig: hmac-sha256-v2:f125c192:1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef\n"
        "---\n",
        encoding="utf-8",
    )
    rc_scope, payload_scope = _run_gate(
        repo,
        "--changed-files",
        "src/novo.py",
        "--commit-message",
        "fix(T-20261228-slides-only): sneak python code under slides task",
    )
    assert rc_scope != 0, f"Task-Spec de slides não pode autorizar src/novo.py: {payload_scope}"

    # 2. Task-Spec cobrindo src/novo.py mas com assinatura inventada/zerada -> reprovar!
    (repo / "tasks" / "T-20261228-fake-sig.md").write_text(
        "---\n"
        "id: T-20261228-fake-sig\n"
        "status: ready\n"
        "touches_paths:\n"
        "  - src/novo.py\n"
        "creates_paths: []\n"
        "signed_off: true\n"
        "signed_off_sig: hmac-sha256-v2:deadbeef:0000000000000000000000000000000000000000000000000000000000000000\n"
        "---\n",
        encoding="utf-8",
    )
    rc_sig, payload_sig = _run_gate(
        repo,
        "--changed-files",
        "src/novo.py",
        "--commit-message",
        "fix(T-20261228-fake-sig): fabricated zeroed signature",
    )
    assert rc_sig != 0, f"Assinatura inventada/zerada deveria ser recusada: {payload_sig}"
