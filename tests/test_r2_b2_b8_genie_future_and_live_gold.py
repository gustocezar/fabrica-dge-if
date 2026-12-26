"""Rodada 2 — B2 & B8 (TDD): reprovar timestamp futuro (2030) na prova da Genie e comparar gold_orders_daily ao vivo contra a cópia estática."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = REPO_ROOT / "scripts" / "genie-parity-validator.py"


def _load_validator():
    spec = importlib.util.spec_from_file_location("genie_parity_validator_r2", VALIDATOR)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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


def test_b2_future_validated_at_timestamp_is_rejected(tmp_path: Path):
    repo = _clone_repo_for_genie(tmp_path)
    p = repo / "docs" / "GENIE-PARITY-PROOF.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["ok"] = True
    data["validated_at"] = "2030-01-01T00:00:00+00:00"
    p.write_text(json.dumps(data), encoding="utf-8")

    proc = subprocess.run(
        [sys.executable, str(VALIDATOR), "--repo-root", str(repo)],
        capture_output=True,
        text=True,
        check=False,
    )
    out = json.loads(proc.stdout)
    assert proc.returncode == 1, f"Timestamp futuro (2030) deveria reprovar com exit code 1: {out}"
    assert out.get("ok") is False
    assert out.get("live_proof_status") == "FUTURE_TIMESTAMP"
    assert (out.get("live_proof_age_days") or 0) < 0


def test_b8_static_copy_labeled_and_live_gold_comparison_detects_drift():
    mod = _load_validator()
    res = mod.verify_five_way_on_official_dataset(REPO_ROOT)
    assert res.get("official_dataset_kind") == "static_snapshot_copy"
    assert "cópia" in str(res.get("official_dataset_description", "")).lower()

    assert hasattr(mod, "compare_live_gold_rows_with_static_copy"), (
        "genie-parity-validator.py deve expor compare_live_gold_rows_with_static_copy para o modo --live"
    )
    same = mod.compare_live_gold_rows_with_static_copy(list(mod.OFFICIAL_DATABRICKS_GOLD_ROWS))
    assert same["matches_static_copy"] is True
    assert same["differences"] == []

    drifted_rows = [dict(r) for r in mod.OFFICIAL_DATABRICKS_GOLD_ROWS]
    drifted_rows[0]["net_revenue"] = 99999.0
    diff = mod.compare_live_gold_rows_with_static_copy(drifted_rows)
    assert diff["matches_static_copy"] is False
    assert len(diff["differences"]) >= 1

    src = VALIDATOR.read_text(encoding="utf-8")
    assert "gold_orders_daily" in src and "compare_live_gold_rows_with_static_copy(" in src
    assert "live_gold_vs_static_copy" in src
