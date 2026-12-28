"""Rodada 3 — A7 (TDD): DQ Gate concilia gross_revenue, net_revenue e completed_orders e aplica primary_key, not_null, allowed_statuses e allowed_currencies do contrato."""

from __future__ import annotations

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
        .appName("test-r3-a7-dq-contract")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def _make_tables(
    spark,
    *,
    ts: str,
    silver_rows=None,
    gold_rows=None,
    gold_bi_rows=None,
):
    from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType

    silver_schema = StructType(
        [
            StructField("order_id", StringType(), True),
            StructField("customer_id", StringType(), True),
            StructField("customer_email_hash", StringType(), True),
            StructField("order_date", StringType(), True),
            StructField("updated_at", StringType(), True),
            StructField("currency", StringType(), True),
            StructField("status", StringType(), True),
            StructField("gross_amount", DoubleType(), True),
            StructField("discount_amount", DoubleType(), True),
            StructField("net_amount", DoubleType(), True),
        ]
    )
    gold_schema = StructType(
        [
            StructField("order_date", StringType(), True),
            StructField("currency", StringType(), True),
            StructField("order_count", LongType(), True),
            StructField("gross_revenue", DoubleType(), True),
            StructField("net_revenue", DoubleType(), True),
        ]
    )
    gold_bi_schema = StructType(
        [
            StructField("order_date", StringType(), True),
            StructField("country_code", StringType(), True),
            StructField("currency_code", StringType(), True),
            StructField("completed_orders", LongType(), True),
            StructField("gross_revenue", DoubleType(), True),
            StructField("net_revenue", DoubleType(), True),
            StructField("fx_rate_date", StringType(), True),
            StructField("fx_rate_to_brl", DoubleType(), True),
            StructField("fx_source", StringType(), True),
            StructField("gross_revenue_brl", DoubleType(), True),
            StructField("net_revenue_brl", DoubleType(), True),
        ]
    )

    s_rows = silver_rows or [
        ("ORD-1", "C1", "h1", "2026-12-20", ts, "BRL", "COMPLETED", 220.0, 20.0, 200.0),
        ("ORD-2", "C2", "h2", "2026-12-20", ts, "USD", "COMPLETED", 110.0, 10.0, 100.0),
    ]
    g_rows = gold_rows or [
        ("2026-12-20", "BRL", 1, 220.0, 200.0),
        ("2026-12-20", "USD", 1, 110.0, 100.0),
    ]
    if gold_bi_rows is not None and gold_bi_rows and len(gold_bi_rows[0]) == 5:
        bi_rows = [
            (
                od,
                cc,
                "BRL" if cc == "BR" else "USD",
                co,
                gr,
                nr,
                "2026-12-20" if cc == "BR" else "2026-12-18",
                1.0 if cc == "BR" else 5.5,
                "NATIVE_BRL" if cc == "BR" else "BCB_PTAX_OLINDA",
                round(gr * (1.0 if cc == "BR" else 5.5), 2),
                round(nr * (1.0 if cc == "BR" else 5.5), 2),
            )
            for (od, cc, co, gr, nr) in gold_bi_rows
        ]
    else:
        bi_rows = gold_bi_rows or [
            ("2026-12-20", "BR", "BRL", 1, 220.0, 200.0, "2026-12-20", 1.0, "NATIVE_BRL", 220.0, 200.0),
            ("2026-12-20", "US", "USD", 1, 110.0, 100.0, "2026-12-18", 5.5, "BCB_PTAX_OLINDA", 605.0, 550.0),
        ]
    bronze_df = spark.createDataFrame(
        [("ORD-1", ts), ("ORD-2", ts), ("BAD-1", ts)] + [("ORD-1", ts) for _ in range(17)],
        ["order_id", "_ingested_at"],
    )
    q_df = spark.createDataFrame([("BAD-1", "invalid_status:BAD")], ["order_id", "_quarantine_reason"])
    fx_df = spark.createDataFrame(
        [("2026-12-18", "USD", 5.5, "BCB_PTAX_OLINDA")],
        ["rate_date", "currency_code", "rate_to_brl", "source_name"],
    )

    dfs = {
        "cat.sch.bronze_orders_raw": bronze_df,
        "cat.sch.silver_orders_clean": spark.createDataFrame(s_rows, schema=silver_schema),
        "cat.sch.gold_daily_orders_revenue": spark.createDataFrame(g_rows, schema=gold_schema),
        "cat.sch.gold_orders_daily": spark.createDataFrame(bi_rows, schema=gold_bi_schema),
        "cat.sch.silver_orders_quarantine": q_df,
        "cat.reference_fx.bcb_ptax_daily_rates": fx_df,
    }
    return lambda fqn: dfs[fqn]


def test_a7_dq_gate_fails_on_gross_revenue_x10_and_completed_orders_x10(spark):
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()

    # 1. gross_revenue x10 na Gold (net_revenue intacta) -> DEVE REPROVAR
    res_gross = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        "cat",
        "sch",
        df_loader=_make_tables(
            spark,
            ts=ts,
            gold_rows=[("2026-12-20", "BRL", 1, 2200.0, 200.0), ("2026-12-20", "USD", 1, 110.0, 100.0)],
            gold_bi_rows=[("2026-12-20", "BR", 1, 2200.0, 200.0), ("2026-12-20", "US", 1, 110.0, 100.0)],
        ),
        now_utc=now,
    )
    assert res_gross["passed"] is False, f"DQ Gate aprovou gross_revenue x10: {res_gross}"
    assert res_gross["checks"]["silver_to_gold_reconciled"] is False

    # 2. completed_orders x10 na Gold BI (net_revenue e gross_revenue intactas) -> DEVE REPROVAR
    res_orders = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        "cat",
        "sch",
        df_loader=_make_tables(
            spark,
            ts=ts,
            gold_bi_rows=[("2026-12-20", "BR", 10, 220.0, 200.0), ("2026-12-20", "US", 1, 110.0, 100.0)],
        ),
        now_utc=now,
    )
    assert res_orders["passed"] is False, f"DQ Gate aprovou completed_orders x10: {res_orders}"
    assert res_orders["checks"]["gold_bi_reconciled"] is False


def test_a7_dq_gate_enforces_silver_primary_key_not_null_allowed_statuses_and_currencies(spark):
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()

    # 3. Silver com order_id duplicado (mesmo com Gold igual à soma) -> DEVE REPROVAR primary_key
    res_dup = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        "cat",
        "sch",
        df_loader=_make_tables(
            spark,
            ts=ts,
            silver_rows=[
                ("ORD-DUP", "C1", "h1", "2026-12-20", ts, "BRL", "COMPLETED", 110.0, 10.0, 100.0),
                ("ORD-DUP", "C1", "h1", "2026-12-20", ts, "BRL", "COMPLETED", 110.0, 10.0, 100.0),
            ],
            gold_rows=[("2026-12-20", "BRL", 2, 220.0, 200.0)],
            gold_bi_rows=[("2026-12-20", "BR", 2, 220.0, 200.0)],
        ),
        now_utc=now,
    )
    assert res_dup["passed"] is False, f"DQ Gate aprovou order_id duplicado na Silver: {res_dup}"
    assert res_dup["checks"]["silver_primary_key_unique"] is False

    # 4. Silver com customer_id NULL (viola not_null) -> DEVE REPROVAR
    res_null = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        "cat",
        "sch",
        df_loader=_make_tables(
            spark,
            ts=ts,
            silver_rows=[("ORD-1", None, "h1", "2026-12-20", ts, "BRL", "COMPLETED", 220.0, 20.0, 200.0)],
            gold_rows=[("2026-12-20", "BRL", 1, 220.0, 200.0)],
            gold_bi_rows=[("2026-12-20", "BR", 1, 220.0, 200.0)],
        ),
        now_utc=now,
    )
    assert res_null["passed"] is False, f"DQ Gate aprovou customer_id NULL na Silver: {res_null}"
    assert res_null["checks"]["contract_not_null_enforced"] is False

    # 5. Silver com status fora de allowed_statuses -> DEVE REPROVAR
    res_status = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        "cat",
        "sch",
        df_loader=_make_tables(
            spark,
            ts=ts,
            silver_rows=[
                ("ORD-1", "C1", "h1", "2026-12-20", ts, "BRL", "COMPLETED", 220.0, 20.0, 200.0),
                ("ORD-2", "C2", "h2", "2026-12-20", ts, "BRL", "BOGUS", 50.0, 0.0, 50.0),
            ],
            gold_rows=[("2026-12-20", "BRL", 1, 220.0, 200.0)],
            gold_bi_rows=[("2026-12-20", "BR", 1, 220.0, 200.0)],
        ),
        now_utc=now,
    )
    assert res_status["passed"] is False, f"DQ Gate aprovou status BOGUS na Silver: {res_status}"
    assert res_status["checks"]["silver_allowed_statuses_enforced"] is False

    # 6. Silver saudável -> PASSA
    res_ok = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        "cat",
        "sch",
        df_loader=_make_tables(spark, ts=ts),
        now_utc=now,
    )
    assert res_ok["passed"] is True
    assert all(res_ok["checks"].values())
