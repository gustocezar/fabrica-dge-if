"""Rodada 3 — A1 (TDD): receita histórica em BRL usa taxa da data do pedido (ou última anterior) e não muda com cotações futuras."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from databricks_factory.metrics import bcb_ptax_sync
from databricks_factory.pipelines import orders_sdp

REPO_ROOT = Path(__file__).resolve().parents[1]


def _ensure_java_home() -> None:
    if os.environ.get("JAVA_HOME"):
        return
    for cand in (
        "/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home",
        "/usr/local/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home",
        "/usr/lib/jvm/java-17-openjdk-amd64",
        "/usr/lib/jvm/java-17-openjdk-arm64",
        "/usr/lib/jvm/default-java",
    ):
        if Path(cand).exists():
            os.environ["JAVA_HOME"] = cand
            os.environ["PATH"] = f"{cand}/bin:{os.environ.get('PATH', '')}"
            return


@pytest.fixture(scope="module")
def spark():
    _ensure_java_home()
    from pyspark.sql import SparkSession

    session = (
        SparkSession.builder.master("local[1]")
        .appName("test-r3-a1-historical-fx")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def test_a1_historical_fx_uses_order_date_rate_prior_fallback_and_ignores_future_rates(spark):
    """Dois pedidos USD em datas diferentes usam taxas diferentes; fim de semana usa última anterior; nova cotação não altera pedidos antigos."""
    gold_daily = spark.createDataFrame(
        [
            # Sexta 09/Jan (tem cotação própria USD = 5.50)
            ("2026-01-09", "USD", 1, 100.0, 100.0),
            # Domingo 11/Jan (sem cotação -> deve usar última anterior: sexta 09/Jan = 5.50)
            ("2026-01-11", "USD", 1, 200.0, 200.0),
            # Terça 20/Jan (tem cotação própria USD = 6.00)
            ("2026-01-20", "USD", 1, 100.0, 100.0),
            # Pedido em BRL no domingo 11/Jan -> taxa 1.00
            ("2026-01-11", "BRL", 1, 300.0, 300.0),
        ],
        ["order_date", "currency", "order_count", "gross_revenue", "net_revenue"],
    )

    fx_initial = spark.createDataFrame(
        [
            ("2026-01-09", "BR", "BRL", "BRL", 1.0, 1.0, 1.0, "NATIVE_BRL"),
            ("2026-01-09", "US", "USD", "BRL", 5.49, 5.50, 5.50, "BCB_PTAX_OLINDA"),
            ("2026-01-20", "BR", "BRL", "BRL", 1.0, 1.0, 1.0, "NATIVE_BRL"),
            ("2026-01-20", "US", "USD", "BRL", 5.99, 6.00, 6.00, "BCB_PTAX_OLINDA"),
        ],
        ["rate_date", "country_code", "currency_code", "base_currency", "buy_rate_to_brl", "sell_rate_to_brl", "rate_to_brl", "source_name"],
    )

    gold_v1 = orders_sdp.build_gold_orders_daily(gold_daily, fx_daily_df=fx_initial)
    rows_v1 = {(str(r["order_date"]), r["country_code"]): r.asDict() for r in gold_v1.collect()}

    assert rows_v1[("2026-01-09", "US")]["fx_rate_to_brl"] == pytest.approx(5.50)
    assert rows_v1[("2026-01-09", "US")]["net_revenue_brl"] == pytest.approx(550.0)
    assert str(rows_v1[("2026-01-09", "US")]["fx_rate_date"]) == "2026-01-09"

    # Dia sem cotação (domingo 11/Jan) usa a última cotação anterior (sexta 09/Jan = 5.50)
    assert rows_v1[("2026-01-11", "US")]["fx_rate_to_brl"] == pytest.approx(5.50)
    assert rows_v1[("2026-01-11", "US")]["net_revenue_brl"] == pytest.approx(1100.0)
    assert str(rows_v1[("2026-01-11", "US")]["fx_rate_date"]) == "2026-01-09"

    # Data diferente (20/Jan) usa taxa diferente (6.00)
    assert rows_v1[("2026-01-20", "US")]["fx_rate_to_brl"] == pytest.approx(6.00)
    assert rows_v1[("2026-01-20", "US")]["net_revenue_brl"] == pytest.approx(600.0)
    assert str(rows_v1[("2026-01-20", "US")]["fx_rate_date"]) == "2026-01-20"

    # BRL permanece 1.0
    assert rows_v1[("2026-01-11", "BR")]["fx_rate_to_brl"] == pytest.approx(1.0)
    assert rows_v1[("2026-01-11", "BR")]["net_revenue_brl"] == pytest.approx(300.0)

    # Nova cotação mais recente (01/Fev = 7.50) NÃO pode alterar pedidos antigos de janeiro
    fx_with_new_rate = fx_initial.unionByName(
        spark.createDataFrame(
            [
                ("2026-02-01", "BR", "BRL", "BRL", 1.0, 1.0, 1.0, "NATIVE_BRL"),
                ("2026-02-01", "US", "USD", "BRL", 7.49, 7.50, 7.50, "BCB_PTAX_OLINDA"),
            ],
            fx_initial.schema,
        )
    )
    gold_v2 = orders_sdp.build_gold_orders_daily(gold_daily, fx_daily_df=fx_with_new_rate)
    rows_v2 = {(str(r["order_date"]), r["country_code"]): r.asDict() for r in gold_v2.collect()}

    for key in (("2026-01-09", "US"), ("2026-01-11", "US"), ("2026-01-20", "US"), ("2026-01-11", "BR")):
        assert rows_v2[key]["net_revenue_brl"] == pytest.approx(rows_v1[key]["net_revenue_brl"])
        assert rows_v2[key]["fx_rate_to_brl"] == pytest.approx(rows_v1[key]["fx_rate_to_brl"])


def test_a1_bcb_ptax_sync_supports_historical_multi_date_series_and_merge():
    """O sync de câmbio deve carregar série histórica (várias datas) e gerar MERGE multi-data (não só a última cotação)."""
    assert callable(getattr(bcb_ptax_sync, "fetch_bcb_ptax_usd_history", None)), (
        "bcb_ptax_sync deve expor fetch_bcb_ptax_usd_history para carga histórica"
    )
    assert callable(getattr(bcb_ptax_sync, "fetch_mxn_to_brl_history", None)), (
        "bcb_ptax_sync deve expor fetch_mxn_to_brl_history para carga histórica"
    )

    usd_hist = [
        {"rate_date": "2026-01-09", "country_code": "US", "currency_code": "USD", "base_currency": "BRL", "buy_rate_to_brl": 5.49, "sell_rate_to_brl": 5.50, "rate_to_brl": 5.50, "source_name": "BCB_PTAX_OLINDA"},
        {"rate_date": "2026-01-20", "country_code": "US", "currency_code": "USD", "base_currency": "BRL", "buy_rate_to_brl": 5.99, "sell_rate_to_brl": 6.00, "rate_to_brl": 6.00, "source_name": "BCB_PTAX_OLINDA"},
    ]
    mxn_hist = [
        {"rate_date": "2026-01-09", "country_code": "MX", "currency_code": "MXN", "base_currency": "BRL", "buy_rate_to_brl": 0.27, "sell_rate_to_brl": 0.27, "rate_to_brl": 0.27, "source_name": "ECB_FRANKFURTER_CROSS_TO_BRL"},
        {"rate_date": "2026-01-20", "country_code": "MX", "currency_code": "MXN", "base_currency": "BRL", "buy_rate_to_brl": 0.29, "sell_rate_to_brl": 0.29, "rate_to_brl": 0.29, "source_name": "ECB_FRANKFURTER_CROSS_TO_BRL"},
    ]
    stmts = bcb_ptax_sync.build_fx_ddl_and_merge_sql("main", usd_hist, mxn_hist)
    merge_sql = next(s for s in stmts if "MERGE INTO" in s)
    assert "2026-01-09" in merge_sql and "2026-01-20" in merge_sql
    assert "5.5" in merge_sql and "6.0" in merge_sql
    assert "0.27" in merge_sql and "0.29" in merge_sql
