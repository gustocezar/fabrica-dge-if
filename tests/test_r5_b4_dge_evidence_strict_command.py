"""Rodada 5 — B4 (TDD):
1. `scripts/validate-dge-evidences.py` reprova bypass com `python3 -c 'print("pytest tests/test_x.py")'`
   (e equivalentes `bash -c 'echo ...'`) comparando a invocação real em vez de busca por substring.
2. `--allow-legacy-demands DEM-001 --rerun` reexecuta automaticamente TODAS as demandas não legadas
   (inclusive demandas novas como `DEM-099`), sem lista fixa `--demands`.
3. No `fabrica-dge-if`, `.github/workflows/ci-dge-if.yml` não fixa `--demands DEM-003 DEM-005` e
   usa `--allow-legacy-demands ... --rerun`.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_SCRIPT = REPO_ROOT / "scripts" / "validate-dge-evidences.py"
CI_DGE = REPO_ROOT / ".github" / "workflows" / "ci-dge-if.yml"


def _make_dge_repo(tmp_path: Path, nodes_spec: list[tuple[str, str, str, str]]) -> Path:
    dg = tmp_path / "delivery-graph"
    demands = []
    reqs = []
    nodes = []
    seen_d = set()
    for dem_id, node_id, validation, executed_cmd in nodes_spec:
        if dem_id not in seen_d:
            demands.append({"id": dem_id, "title": f"Demand {dem_id}"})
            seen_d.add(dem_id)
        req_id = f"REQ-{node_id}"
        reqs.append({"id": req_id, "demand_id": dem_id, "statement": "test"})
        nodes.append(
            {
                "id": node_id,
                "title": f"Node {node_id}",
                "status": "done",
                "requirement_ids": [req_id],
                "validation": {"required": [validation], "evidence_path": f"delivery-graph/demands/{dem_id}/evidence/{node_id}/"},
            }
        )
        evd_dir = dg / "demands" / dem_id / "evidence" / node_id / "artifacts"
        evd_dir.mkdir(parents=True, exist_ok=True)
        (dg / "demands" / dem_id / "evidence" / node_id / "evidence.json").write_text(
            json.dumps(
                {
                    "node_id": node_id,
                    "items": [
                        {
                            "id": "EVD-001",
                            "satisfies": validation,
                            "result": "pass",
                            "artifact": "artifacts/EVD-001-command.json",
                        }
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (evd_dir / "EVD-001-command.json").write_text(
            json.dumps({"command": executed_cmd, "exit_code": 0, "stdout": "ok\n", "stderr": ""}, indent=2),
            encoding="utf-8",
        )
    (dg / "graph.json").write_text(
        json.dumps({"graph": {"id": "DGE-TEST"}, "demands": demands, "requirements": reqs, "nodes": nodes}, indent=2),
        encoding="utf-8",
    )
    return tmp_path


def test_b4_rejects_python_c_print_pytest_spoofing(tmp_path: Path) -> None:
    fake_repo = _make_dge_repo(
        tmp_path,
        [
            (
                "DEM-099",
                "NODE-099",
                "PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_x.py",
                'python3 -c \'print("pytest tests/test_x.py")\'',
            )
        ],
    )
    proc = subprocess.run(
        [sys.executable, str(VALIDATOR_SCRIPT), "--repo-root", str(fake_repo)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0, f"Bypass python3 -c print(pytest) deveria reprovar: {proc.stdout}"
    payload = json.loads(proc.stdout)
    assert payload["ok"] is False


def test_b4_reruns_all_non_legacy_demands_automatically(tmp_path: Path) -> None:
    # DEM-001 (legada, pulada no rerun estrito) + DEM-099 (nova, DEVE ser reexecutada mesmo sem --demands)
    test_file = tmp_path / "test_dummy_b4.py"
    test_file.write_text("def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    real_cmd = f"{sys.executable} -m pytest -q test_dummy_b4.py"
    fake_repo = _make_dge_repo(
        tmp_path,
        [
            ("DEM-001", "NODE-001", "validate_contract.py", f"{sys.executable} --version"),
            ("DEM-099", "NODE-099", "pytest -q test_dummy_b4.py", real_cmd),
        ],
    )
    proc = subprocess.run(
        [
            sys.executable,
            str(VALIDATOR_SCRIPT),
            "--repo-root",
            str(fake_repo),
            "--allow-legacy-demands",
            "DEM-001",
            "--rerun",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Reexecução automática de demanda não legada falhou: {proc.stdout}\n{proc.stderr}"
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert payload["rerun_count"] == 1


def test_b4_ci_dge_does_not_hardcode_dem003_dem005_rerun() -> None:
    if not CI_DGE.exists():
        return
    txt = CI_DGE.read_text(encoding="utf-8")
    assert "--demands DEM-003 DEM-005" not in txt, (
        "ci-dge-if.yml não pode fixar --demands DEM-003 DEM-005 (deve reexecutar todas as demandas não legadas)"
    )
    assert "--allow-legacy-demands" in txt and "--rerun" in txt
