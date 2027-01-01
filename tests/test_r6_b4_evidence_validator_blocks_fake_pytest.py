"""TDD tests for Rodada 6 B4: validate-dge-evidences.py must reject fake pytest commands and 0-passed outputs."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_SCRIPT = REPO_ROOT / "scripts" / "validate-dge-evidences.py"


def _make_evidence_fixture(
    tmp_path: Path,
    *,
    validation_spec: str,
    recorded_cmd: str,
    recorded_stdout: str = "1 passed in 0.05s\n",
) -> Path:
    repo = tmp_path / "dge_evd"
    evd_dir = repo / "delivery-graph" / "demands" / "DEM-099" / "evidence" / "NODE-099"
    art_dir = evd_dir / "artifacts"
    art_dir.mkdir(parents=True, exist_ok=True)

    (repo / "delivery-graph" / "graph.json").write_text(
        json.dumps(
            {
                "demands": [{"id": "DEM-099", "title": "Test demand"}],
                "requirements": [{"id": "REQ-099", "demand": "DEM-099"}],
                "nodes": [
                    {
                        "id": "NODE-099",
                        "status": "done",
                        "requirement_ids": ["REQ-099"],
                        "validation": {"required": [validation_spec]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (art_dir / "EVD-001-command.json").write_text(
        json.dumps(
            {
                "command": recorded_cmd,
                "exit_code": 0,
                "stdout": recorded_stdout,
                "stderr": "",
            }
        ),
        encoding="utf-8",
    )
    (evd_dir / "evidence.json").write_text(
        json.dumps(
            {
                "items": [
                    {
                        "id": "EVD-001",
                        "satisfies": validation_spec,
                        "result": "pass",
                        "artifact": "artifacts/EVD-001-command.json",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    return repo


@pytest.mark.parametrize(
    "bad_cmd",
    [
        "pytest --collect-only tests/test_x.py",
        "pytest --version tests/test_x.py",
        "pytest tests/test_x.py -k nada_existe",
        "pytest tests/test_x.py --deselect tests/test_x.py",
        "ls pytest tests/test_x.py",
    ],
)
def test_r6_b4_blocks_all_five_audit_fake_pytest_bypasses(tmp_path: Path, bad_cmd: str) -> None:
    repo = _make_evidence_fixture(
        tmp_path,
        validation_spec="pytest tests/test_x.py",
        recorded_cmd=bad_cmd,
        recorded_stdout="1 passed in 0.01s\n",
    )
    proc = subprocess.run(
        [sys.executable, str(VALIDATOR_SCRIPT), "--repo-root", str(repo)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0, f"Comando enganoso '{bad_cmd}' DEVERIA ser recusado: {proc.stdout}"
    payload = json.loads(proc.stdout)
    assert payload["ok"] is False
    assert payload["violations"]


def test_r6_b4_rejects_pytest_artifact_with_zero_passed_tests_and_accepts_real_passed(tmp_path: Path) -> None:
    repo_zero = _make_evidence_fixture(
        tmp_path / "zero",
        validation_spec="pytest tests/test_x.py",
        recorded_cmd="pytest tests/test_x.py",
        recorded_stdout="no tests ran in 0.01s\n",
    )
    proc_zero = subprocess.run(
        [sys.executable, str(VALIDATOR_SCRIPT), "--repo-root", str(repo_zero)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_zero.returncode != 0, f"Saída sem testes aprovados DEVE ser recusada: {proc_zero.stdout}"

    repo_ok = _make_evidence_fixture(
        tmp_path / "ok",
        validation_spec="pytest tests/test_x.py",
        recorded_cmd="env PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_x.py",
        recorded_stdout="3 passed in 0.05s\n",
    )
    proc_ok = subprocess.run(
        [sys.executable, str(VALIDATOR_SCRIPT), "--repo-root", str(repo_ok)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_ok.returncode == 0, f"Prova real com >=1 teste aprovado deve passar: {proc_ok.stdout}"
