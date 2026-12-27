"""Rodada 4 — B3 (TDD):
scripts/validate-dge-evidences.py deve:
  - reprovar provas vazias como `echo ok` quando a validação exigida pelo nó é `pytest -v`;
  - aprovar nós cujos comandos gravados correspondem à validação exigida;
  - suportar --rerun para reexecutar o comando gravado e falhar se a reexecução falhar.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_SCRIPT = REPO_ROOT / "scripts" / "validate-dge-evidences.py"


def _make_fake_dge_repo(tmp_path: Path, *, validation: str, executed_cmd: str) -> Path:
    dg = tmp_path / "delivery-graph"
    evd_dir = dg / "demands" / "DEM-999" / "evidence" / "NODE-999" / "artifacts"
    evd_dir.mkdir(parents=True, exist_ok=True)
    graph = {
        "graph": {"id": "DGE-TEST", "title": "Test"},
        "demands": [{"id": "DEM-999", "title": "Test demand"}],
        "requirements": [{"id": "REQ-999", "demand_id": "DEM-999", "statement": "Test"}],
        "nodes": [
            {
                "id": "NODE-999",
                "title": "Test node",
                "status": "done",
                "requirements": ["REQ-999"],
                "validation": [validation],
            }
        ],
    }
    (dg / "graph.json").write_text(json.dumps(graph, indent=2), encoding="utf-8")
    evidence = {
        "node_id": "NODE-999",
        "items": [
            {
                "id": "EVD-001",
                "satisfies": validation,
                "result": "pass",
                "artifact": "artifacts/EVD-001-command.json",
            }
        ],
    }
    (dg / "demands" / "DEM-999" / "evidence" / "NODE-999" / "evidence.json").write_text(
        json.dumps(evidence, indent=2), encoding="utf-8"
    )
    artifact = {
        "command": executed_cmd,
        "exit_code": 0,
        "stdout": "ok\n",
        "stderr": "",
    }
    (evd_dir / "EVD-001-command.json").write_text(json.dumps(artifact, indent=2), encoding="utf-8")
    return tmp_path


def test_b3_rejects_echo_ok_claiming_to_satisfy_pytest_v(tmp_path: Path):
    assert VALIDATOR_SCRIPT.exists(), "scripts/validate-dge-evidences.py não existe"
    fake_repo = _make_fake_dge_repo(tmp_path, validation="pytest -v", executed_cmd="echo ok")
    proc = subprocess.run(
        [sys.executable, str(VALIDATOR_SCRIPT), "--repo-root", str(fake_repo)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0, f"Prova vazia 'echo ok' deveria ser reprovada: {proc.stdout}\n{proc.stderr}"
    payload = json.loads(proc.stdout)
    assert payload["ok"] is False
    assert payload["violations"], "Deve reportar violação de correspondência de comando"


def test_b3_passes_matching_command_and_reruns_with_flag(tmp_path: Path):
    assert VALIDATOR_SCRIPT.exists(), "scripts/validate-dge-evidences.py não existe"
    cmd = f"{sys.executable} -c \"print('real-check-ok')\""
    fake_repo = _make_fake_dge_repo(tmp_path, validation=cmd, executed_cmd=cmd)
    proc = subprocess.run(
        [sys.executable, str(VALIDATOR_SCRIPT), "--repo-root", str(fake_repo), "--rerun"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Prova legítima falhou no --rerun: {proc.stdout}\n{proc.stderr}"
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert payload["rerun_count"] == 1


def test_b3_rerun_fails_when_recorded_command_now_fails(tmp_path: Path):
    assert VALIDATOR_SCRIPT.exists(), "scripts/validate-dge-evidences.py não existe"
    cmd = f"{sys.executable} -c \"import sys; sys.exit(1)\""
    fake_repo = _make_fake_dge_repo(tmp_path, validation=cmd, executed_cmd=cmd)
    proc = subprocess.run(
        [sys.executable, str(VALIDATOR_SCRIPT), "--repo-root", str(fake_repo), "--rerun"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0, "Reexecução com exit code 1 deve reprovar o auditor"
    assert json.loads(proc.stdout)["ok"] is False
