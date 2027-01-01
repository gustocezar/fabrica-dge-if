"""TDD tests for Rodada 6 B3: Flow gate must protect tests/, delivery-graph/, and .intentwise/, and block weakened assertions without demand."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
GATE_SCRIPT = REPO_ROOT / "scripts" / "validate-factory-flow-gate.py"


def _git(repo: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def _make_dge_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "dge_b3"
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")

    (repo / "delivery-graph").mkdir(parents=True)
    (repo / ".intentwise" / "ready").mkdir(parents=True)
    (repo / "tests").mkdir(parents=True)

    (repo / "delivery-graph" / "graph.json").write_text(
        json.dumps(
            {
                "demands": [{"id": "DEM-001", "title": "Closed demand"}],
                "requirements": [{"id": "REQ-001", "demand": "DEM-001"}],
                "nodes": [{"id": "NODE-001", "requirement_ids": ["REQ-001"], "status": "done"}],
            }
        ),
        encoding="utf-8",
    )
    (repo / ".intentwise" / "ready" / "IW-001.md").write_text(
        "Status: APPROVED\nDEM-001\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_gate.py").write_text(
        'def test_important():\n    res = {"passed": True}\n    assert res["passed"] is True\n',
        encoding="utf-8",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "init baseline")
    return repo


def test_r6_b3_weakening_test_assertion_without_demand_is_rejected(tmp_path: Path) -> None:
    repo = _make_dge_repo(tmp_path)
    base_sha = _git(repo, "rev-parse", "HEAD")

    # Sabotage test: replace real assertion with `assert True` without any demand
    (repo / "tests" / "test_gate.py").write_text(
        "def test_important():\n    assert True\n",
        encoding="utf-8",
    )
    _git(repo, "add", "tests/test_gate.py")
    _git(repo, "commit", "-q", "-m", "chore: tweak test")

    proc = subprocess.run(
        [sys.executable, str(GATE_SCRIPT), "--repo-root", str(repo), "--base-ref", base_sha, "--head-ref", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0, f"Afrouxar asserção em tests/ sem demanda DEVE reprovar: {proc.stdout}"
    payload = json.loads(proc.stdout)
    assert payload["ok"] is False
    assert "tests/test_gate.py" in payload["protected_files_changed"]
    assert payload["failed_commits"]
    assert payload["failed_commits"][0].get("weakened_assertions"), (
        f"Enfraquecimento de asserção (assert True) deve ser sinalizado: {payload}"
    )


def test_r6_b3_modifying_delivery_graph_or_intentwise_without_open_demand_is_rejected(tmp_path: Path) -> None:
    repo = _make_dge_repo(tmp_path)
    base_sha = _git(repo, "rev-parse", "HEAD")

    (repo / ".intentwise" / "ready" / "IW-001.md").write_text(
        "Status: APPROVED\nDEM-001\n# tampered\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".intentwise/ready/IW-001.md")
    _git(repo, "commit", "-q", "-m", "chore: edit contract silently")

    proc = subprocess.run(
        [sys.executable, str(GATE_SCRIPT), "--repo-root", str(repo), "--base-ref", base_sha, "--head-ref", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0, f"Editar .intentwise/ sem demanda aberta DEVE reprovar: {proc.stdout}"
    payload = json.loads(proc.stdout)
    assert payload["ok"] is False
    assert ".intentwise/ready/IW-001.md" in payload["protected_files_changed"]

    # Also test delivery-graph/ tampering directly via --changed-files
    proc_dg = subprocess.run(
        [
            sys.executable,
            str(GATE_SCRIPT),
            "--repo-root",
            str(repo),
            "--changed-files",
            "delivery-graph/graph.json",
            "--commit-message",
            "chore: edit graph without demand",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_dg.returncode != 0, f"Editar delivery-graph/ sem demanda DEVE reprovar: {proc_dg.stdout}"
    assert "delivery-graph/graph.json" in json.loads(proc_dg.stdout)["protected_files_changed"]
