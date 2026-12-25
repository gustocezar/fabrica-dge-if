"""Tests for 5th-Endpoint Autonomous Genie Parity Validator (Power BI <-> UC <-> Genie <-> React <-> HTML)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_PATH = REPO_ROOT / "scripts" / "genie-parity-validator.py"


def _load_validator():
    spec = importlib.util.spec_from_file_location("genie_parity_validator", VALIDATOR_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_genie_sql_governance_blocks_forbidden_avg_and_approves_measure():
    mod = _load_validator()
    mv = "main.orders_medallion_dev.orders_executive_metrics"

    good = mod._check_genie_sql_governance(
        f"SELECT `Country Code`, MEASURE(`Net Revenue`) FROM {mv} GROUP BY ALL",
        mv,
    )
    assert good["governance_ok"] is True

    bad = mod._check_genie_sql_governance(
        f"SELECT `Country Code`, AVG(net_revenue) FROM {mv} GROUP BY ALL",
        mv,
    )
    assert bad["governance_ok"] is False and bad["no_forbidden_avg_recalc"] is False


def test_genie_5way_offline_parity_and_live_evidence():
    mod = _load_validator()
    res = mod.validate_genie_offline(REPO_ROOT)
    assert res["ok"] is True
    assert res["genie_readiness_score"] == 100
    assert res["all_genie_sql_governed"] is True
    assert res["last_live_proof_ok"] is True
    assert res["live_proof_status"] == "VALID"
    assert res["local_four_way_comparisons"] >= 103
    assert res["live_genie_comparisons"] == 9
    assert "five_way_total_comparisons" not in res

    proof_json = REPO_ROOT / "docs" / "GENIE-PARITY-PROOF.json"
    assert proof_json.exists()
    proof = json.loads(proof_json.read_text(encoding="utf-8"))
    assert proof["ok"] is True and len(proof["comparisons"]) == 9 and proof["discrepancies"] == []
