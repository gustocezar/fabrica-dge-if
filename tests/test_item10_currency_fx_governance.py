"""Item 10 (TDD): normalização cambial governada (BRL/USD/MXN -> BRL Real) e bloqueio de soma mista sem taxa de câmbio."""

from __future__ import annotations

from pathlib import Path

import pytest

from databricks_factory.metrics.fx_normalization import (
    BASE_CURRENCY,
    DEFAULT_FX_RATES,
    FX_RATE_SOURCE,
    normalize_orders_to_base_currency,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_mixed_currencies_converted_to_brl_base_with_governed_fx_rates():
    rows = [
        {"country_code": "BR", "currency_code": "BRL", "gross_revenue": 1000.0, "net_revenue": 900.0},
        {"country_code": "US", "currency_code": "USD", "gross_revenue": 500.0, "net_revenue": 450.0},
        {"country_code": "MX", "currency_code": "MXN", "gross_revenue": 10000.0, "net_revenue": 9000.0},
    ]
    res = normalize_orders_to_base_currency(rows, base_currency="BRL", fx_rates=DEFAULT_FX_RATES)
    assert res["base_currency"] == BASE_CURRENCY == "BRL"
    assert res["fx_source"] == FX_RATE_SOURCE
    assert sorted(res["currencies_present"]) == ["BRL", "MXN", "USD"]
    assert res["mixed_currencies_detected"] is True
    # 900 * 1.0 = 900; 450 * 5.0 = 2250; 9000 * 0.29 = 2610 => total net = 5760.0 BRL
    # 1000 * 1.0 = 1000; 500 * 5.0 = 2500; 10000 * 0.29 = 2900 => total gross = 6400.0 BRL
    assert res["total_net_revenue_base"] == pytest.approx(5760.0, abs=0.01)
    assert res["total_gross_revenue_base"] == pytest.approx(6400.0, abs=0.01)


def test_missing_fx_rate_fails_closed_instead_of_silently_summing_currencies():
    rows = [
        {"country_code": "BR", "currency_code": "BRL", "gross_revenue": 1000.0, "net_revenue": 900.0},
        {"country_code": "AR", "currency_code": "ARS", "gross_revenue": 5000.0, "net_revenue": 4500.0},
    ]
    with pytest.raises(ValueError, match="ARS"):
        normalize_orders_to_base_currency(rows, base_currency="BRL", fx_rates={"BRL": 1.0, "USD": 5.0})


def test_metric_view_sql_documents_brl_currency_fx_governance():
    sql = (REPO_ROOT / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql").read_text(encoding="utf-8")
    assert "moeda base BRL" in sql and "fx" in sql.lower(), (
        "orders_executive.metric_view.sql deve documentar governança cambial com moeda base BRL (Real)"
    )
