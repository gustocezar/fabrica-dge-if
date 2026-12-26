"""Item 3 (TDD): genie-parity-validator deve reprovar prova ausente, reprovada ou vencida e não somar comparações."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = REPO_ROOT / "scripts" / "genie-parity-validator.py"


def _clone_repo_for_genie(tmp_path: Path) -> Path:
    dst = tmp_path / "repo"
    for rel in (
        "bi/orders_executive",
        "bi/orders_executive_rebuilt",
        "src/databricks_factory/metrics/orders_executive.metric_view.sql",
        "ontology",
        "docs/ONTOLOGY-AND-GENIE-READINESS.md",
        "docs/architecture/pbi-rebuilt-fake-demo.html",
        "docs/GENIE-PARITY-PROOF.json",
        "apps/orders_bi_app",
        "apps/factory_portal",
        "scripts",
    ):
        src_p = REPO_ROOT / rel
        dst_p = dst / rel
        if src_p.is_dir():
            shutil.copytree(src_p, dst_p, ignore=shutil.ignore_patterns("node_modules", ".venv", "__pycache__"))
        elif src_p.exists():
            dst_p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_p, dst_p)
    return dst


def _run_validator(repo_dir: Path, extra_args: list[str] | None = None) -> tuple[int, dict]:
    cmd = [sys.executable, str(VALIDATOR), "--repo-root", str(repo_dir), *(extra_args or [])]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert proc.stdout.strip(), f"Empty stdout (rc={proc.returncode}), stderr:\n{proc.stderr}"
    return proc.returncode, json.loads(proc.stdout)


def test_missing_live_proof_fails_with_exit_code_1(tmp_path: Path):
    repo = _clone_repo_for_genie(tmp_path)
    (repo / "docs" / "GENIE-PARITY-PROOF.json").unlink()
    code, out = _run_validator(repo)
    assert code == 1 and out.get("ok") is False


def test_failed_live_proof_fails_with_exit_code_1(tmp_path: Path):
    repo = _clone_repo_for_genie(tmp_path)
    p = repo / "docs" / "GENIE-PARITY-PROOF.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["ok"] = False
    p.write_text(json.dumps(data), encoding="utf-8")
    code, out = _run_validator(repo)
    assert code == 1 and out.get("ok") is False


def test_expired_live_proof_fails_by_default_7d_and_respects_max_age_days(tmp_path: Path):
    repo = _clone_repo_for_genie(tmp_path)
    p = repo / "docs" / "GENIE-PARITY-PROOF.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["ok"] = True
    data["validated_at"] = (datetime.now(UTC) - timedelta(days=10)).isoformat()
    p.write_text(json.dumps(data), encoding="utf-8")

    code_default, out_default = _run_validator(repo)
    assert code_default == 1 and out_default.get("ok") is False
    assert out_default.get("max_age_days") == 7.0

    code_custom, out_custom = _run_validator(repo, ["--max-age-days", "15"])
    assert code_custom == 0 and out_custom.get("ok") is True


def test_recent_valid_proof_passes_and_separates_local_vs_live_comparisons(tmp_path: Path):
    repo = _clone_repo_for_genie(tmp_path)
    p = repo / "docs" / "GENIE-PARITY-PROOF.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["ok"] = True
    data["validated_at"] = datetime.now(UTC).isoformat()
    p.write_text(json.dumps(data), encoding="utf-8")

    code, out = _run_validator(repo)
    assert code == 0 and out.get("ok") is True
    assert out.get("local_four_way_comparisons") >= 103
    assert out.get("live_genie_comparisons") == 9
    assert "five_way_total_comparisons" not in out
    assert out.get("max_age_days") == 7.0
