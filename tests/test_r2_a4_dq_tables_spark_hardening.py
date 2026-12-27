"""Rodada 2 — A4 (TDD com PySpark local real): gold_orders_daily, conciliação por data/moeda, _ingested_at, idade negativa e agregações Spark."""

from __future__ import annotations

import inspect
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from databricks_factory.quality import dq_runner

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = REPO_ROOT / "src" / "databricks_factory" / "contracts" / "orders_contract.yaml"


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
        .appName("test-dq-runner-a4")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def _make_spark_loader(
    spark,
    *,
    ingested_ts: str,
    silver_updated_at: str | None = None,
    swap_gold_brl_usd: bool = False,
    gold_bi_br_net: float = 200.0,
):
    upd = silver_updated_at or ingested_ts
    bronze_df = spark.createDataFrame(
        [("ORD-1", ingested_ts), ("ORD-2", ingested_ts), ("ORD-3", ingested_ts), ("BAD-1", ingested_ts)]
        + [("ORD-1", ingested_ts) for _ in range(16)],
        ["order_id", "_ingested_at"],
    )
    silver_df = spark.createDataFrame(
        [
            ("ORD-1", "C1", "hash1", "2026-12-20", upd, "BRL", "COMPLETED", 220.0, 20.0, 200.0),
            ("ORD-2", "C2", "hash2", "2026-12-20", upd, "USD", "COMPLETED", 110.0, 10.0, 100.0),
            ("ORD-3", "C3", "hash3", "2026-12-20", upd, "BRL", "CANCELLED", 80.0, 0.0, 80.0),
        ],
        ["order_id", "customer_id", "customer_email_hash", "order_date", "updated_at", "currency", "status", "gross_amount", "discount_amount", "net_amount"],
    )
    brl_net = 100.0 if swap_gold_brl_usd else 200.0
    usd_net = 200.0 if swap_gold_brl_usd else 100.0
    gold_df = spark.createDataFrame(
        [
            ("2026-12-20", "BRL", 1, 220.0, brl_net),
            ("2026-12-20", "USD", 1, 110.0, usd_net),
        ],
        ["order_date", "currency", "order_count", "gross_revenue", "net_revenue"],
    )
    gold_bi_df = spark.createDataFrame(
        [
            ("2026-12-20", "BR", "BRL", 1, 220.0, gold_bi_br_net, "2026-12-20", 1.0, "NATIVE_BRL", 220.0, gold_bi_br_net),
            ("2026-12-20", "US", "USD", 1, 110.0, 100.0, "2026-12-18", 5.5, "BCB_PTAX_OLINDA", 605.0, 550.0),
        ],
        [
            "order_date",
            "country_code",
            "currency_code",
            "completed_orders",
            "gross_revenue",
            "net_revenue",
            "fx_rate_date",
            "fx_rate_to_brl",
            "fx_source",
            "gross_revenue_brl",
            "net_revenue_brl",
        ],
    )
    quarantine_df = spark.createDataFrame(
        [("BAD-1", "invalid_status:BAD")],
        ["order_id", "_quarantine_reason"],
    )
    fx_df = spark.createDataFrame(
        [("2026-12-18", "USD", 5.5, "BCB_PTAX_OLINDA")],
        ["rate_date", "currency_code", "rate_to_brl", "source_name"],
    )

    dfs = {
        "cat.sch.bronze_orders_raw": bronze_df,
        "cat.sch.silver_orders_clean": silver_df,
        "cat.sch.gold_daily_orders_revenue": gold_df,
        "cat.sch.gold_orders_daily": gold_bi_df,
        "cat.sch.silver_orders_quarantine": quarantine_df,
        "cat.reference_fx.bcb_ptax_daily_rates": fx_df,
    }

    def _df_loader(fqn: str):
        assert fqn in dfs, f"Tabela inesperada consultada: {fqn}"
        return dfs[fqn]

    return _df_loader


def test_dq_runner_does_not_collect_full_spark_tables():
    src = inspect.getsource(dq_runner)
    assert "for row in df.collect()" not in src, (
        "dq_runner.py não pode carregar tabelas inteiras com df.collect(); deve usar agregações Spark"
    )


def test_dq_tables_mode_fails_when_gold_orders_daily_diverges(spark):
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()
    res = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="cat",
        schema="sch",
        df_loader=_make_spark_loader(spark, ingested_ts=ts, gold_bi_br_net=999.0),
        now_utc=now,
    )
    assert res["passed"] is False
    assert res["checks"]["gold_bi_reconciled"] is False
    assert "cat.sch.gold_orders_daily" in res["tables_checked"].values()


def test_dq_tables_mode_fails_when_brl_and_usd_are_swapped_with_same_grand_total(spark):
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()
    res = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="cat",
        schema="sch",
        df_loader=_make_spark_loader(spark, ingested_ts=ts, swap_gold_brl_usd=True),
        now_utc=now,
    )
    assert res["passed"] is False
    assert res["checks"]["silver_to_gold_reconciled"] is False


def test_dq_tables_mode_ignores_future_updated_at_and_rejects_stale_or_future_ingested_at(spark):
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)

    # Caso 1: carga de 300 dias atrás + updated_at em 2099 -> DEVE REPROVAR (mede só _ingested_at)
    stale_ingested = (now - timedelta(days=300)).isoformat()
    res_stale = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="cat",
        schema="sch",
        df_loader=_make_spark_loader(spark, ingested_ts=stale_ingested, silver_updated_at="2099-01-01T00:00:00Z"),
        now_utc=now,
    )
    assert res_stale["passed"] is False
    assert res_stale["checks"]["freshness_within_sla_24h"] is False
    assert res_stale["metrics"]["freshness_age_hours"] > 24.0

    # Caso 2: _ingested_at no futuro (2099, idade negativa) -> DEVE REPROVAR
    res_future = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="cat",
        schema="sch",
        df_loader=_make_spark_loader(spark, ingested_ts="2099-01-01T00:00:00Z"),
        now_utc=now,
    )
    assert res_future["passed"] is False
    assert res_future["checks"]["freshness_within_sla_24h"] is False
    assert res_future["metrics"]["freshness_age_hours"] < 0.0

    # Caso 3: saudável -> PASSA
    fresh_ts = (now - timedelta(hours=2)).isoformat()
    res_ok = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="cat",
        schema="sch",
        df_loader=_make_spark_loader(spark, ingested_ts=fresh_ts),
        now_utc=now,
    )
    assert res_ok["passed"] is True
    assert all(res_ok["checks"].values())
