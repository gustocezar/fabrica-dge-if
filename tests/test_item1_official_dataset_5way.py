"""Item 1 (TDD): paridade real das 5 pontas sobre a mesma massa oficial do Databricks (BR=11655, US=6165, MX=3600)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_PATH = REPO_ROOT / "scripts" / "genie-parity-validator.py"


def _load_validator():
    spec = importlib.util.spec_from_file_location("genie_parity_validator_item1", VALIDATOR_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_five_way_parity_cross_checks_all_endpoints_on_official_databricks_dataset():
    mod = _load_validator()
    assert hasattr(mod, "verify_five_way_on_official_dataset"), (
        "genie-parity-validator.py precisa expor verify_five_way_on_official_dataset()"
    )
    res = mod.verify_five_way_on_official_dataset(REPO_ROOT)
    assert res["ok"] is True, f"Paridade 5 pontas na massa oficial falhou: {res}"
    assert res["official_dataset_source"] == "main.orders_medallion_dev.gold_orders_daily"
    assert res["official_rows_count"] == 9
    assert res["by_country_net_revenue"] == {"BR": 11655.0, "US": 6165.0, "MX": 3600.0}
    assert res["total_net_revenue"] == 21420.0
    assert res["discrepancies"] == []
    assert res["endpoints_cross_checked"] == 5

    # Validação offline também deve reportar o cruzamento oficial sem somar contagens locais + live
    offline = mod.validate_genie_offline(REPO_ROOT)
    assert offline["ok"] is True
    assert offline["official_dataset_5way_ok"] is True
    assert offline["local_four_way_comparisons"] >= 103
    assert offline["live_genie_comparisons"] == 9
    assert "five_way_total_comparisons" not in offline
