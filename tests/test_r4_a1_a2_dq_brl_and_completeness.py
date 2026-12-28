"""Rodada 4 — A1 & A2 (TDD com PySpark real):
A1: DQ Gate valida *_brl = valor nativo * fx_rate_to_brl, confere fx_rate_to_brl e fx_rate_date
    contra bcb_ptax_daily_rates e reprova linha sem taxa (4 sabotagens).
A2: DQ Gate garante completude Bronze -> Silver ou Quarentena por order_id distinto
    e trata separadamente registros da Bronze sem order_id.
"""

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
        .appName("test-r4-a1-a2-dq")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def _make_spark_env(
    spark,
    *,
    ts: str,
    bronze_rows=None,
    silver_rows=None,
    quarantine_rows=None,
    gold_rows=None,
    gold_bi_rows=None,
    fx_rows=None,
):
    from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType

    bronze_schema = StructType(
        [
            StructField("order_id", StringType(), True),
            StructField("_ingested_at", StringType(), True),
        ]
    )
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
    quarantine_schema = StructType(
        [
            StructField("order_id", StringType(), True),
            StructField("_quarantine_reason", StringType(), True),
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
    fx_schema = StructType(
        [
            StructField("rate_date", StringType(), True),
            StructField("currency_code", StringType(), True),
            StructField("rate_to_brl", DoubleType(), True),
            StructField("source_name", StringType(), True),
        ]
    )

    b_rows = bronze_rows if bronze_rows is not None else [
        ("ORD-1", ts),
        ("ORD-2", ts),
    ]
    s_rows = silver_rows if silver_rows is not None else [
        ("ORD-1", "C1", "h1", "2026-12-20", ts, "BRL", "COMPLETED", 220.0, 20.0, 200.0),
        ("ORD-2", "C2", "h2", "2026-12-20", ts, "USD", "COMPLETED", 110.0, 10.0, 100.0),
    ]
    q_rows = quarantine_rows if quarantine_rows is not None else []
    g_rows = gold_rows if gold_rows is not None else [
        ("2026-12-20", "BRL", 1, 220.0, 200.0),
        ("2026-12-20", "USD", 1, 110.0, 100.0),
    ]
    bi_rows = gold_bi_rows if gold_bi_rows is not None else [
        ("2026-12-20", "BR", "BRL", 1, 220.0, 200.0, "2026-12-20", 1.0, "NATIVE_BRL", 220.0, 200.0),
        ("2026-12-20", "US", "USD", 1, 110.0, 100.0, "2026-12-18", 5.5, "BCB_PTAX_OLINDA", 605.0, 550.0),
    ]
    f_rows = fx_rows if fx_rows is not None else [
        ("2026-12-18", "USD", 5.5, "BCB_PTAX_OLINDA"),
        ("2026-12-18", "MXN", 0.30, "ECB_FRANKFURTER_CROSS_TO_BRL"),
    ]

    dfs = {
        "cat.sch.bronze_orders_raw": spark.createDataFrame(b_rows, schema=bronze_schema),
        "cat.sch.silver_orders_clean": spark.createDataFrame(s_rows, schema=silver_schema),
        "cat.sch.silver_orders_quarantine": spark.createDataFrame(q_rows, schema=quarantine_schema),
        "cat.sch.gold_daily_orders_revenue": spark.createDataFrame(g_rows, schema=gold_schema),
        "cat.sch.gold_orders_daily": spark.createDataFrame(bi_rows, schema=gold_bi_schema),
        "cat.reference_fx.bcb_ptax_daily_rates": spark.createDataFrame(f_rows, schema=fx_schema),
    }

    return lambda fqn: dfs[fqn]


def test_a1_dq_gate_passes_when_brl_and_fx_rates_are_consistent(spark):
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()
    res = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH, "cat", "sch", df_loader=_make_spark_env(spark, ts=ts), now_utc=now
    )
    assert res["passed"] is True, res
    assert res["checks"]["gold_bi_brl_reconciled"] is True
    assert res["checks"]["gold_bi_fx_rates_verified"] is True


def test_a1_dq_gate_fails_when_net_revenue_brl_is_multiplied_by_10(spark):
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()
    tampered_bi = [
        ("2026-12-20", "BR", "BRL", 1, 220.0, 200.0, "2026-12-20", 1.0, "NATIVE_BRL", 220.0, 200.0),
        ("2026-12-20", "US", "USD", 1, 110.0, 100.0, "2026-12-18", 5.5, "BCB_PTAX_OLINDA", 605.0, 5500.0),
    ]
    res = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH, "cat", "sch", df_loader=_make_spark_env(spark, ts=ts, gold_bi_rows=tampered_bi), now_utc=now
    )
    assert res["passed"] is False
    assert res["checks"]["gold_bi_brl_reconciled"] is False


def test_a1_dq_gate_fails_when_all_fx_rates_and_brl_values_are_null(spark):
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()
    null_fx_bi = [
        ("2026-12-20", "BR", "BRL", 1, 220.0, 200.0, None, None, None, None, None),
        ("2026-12-20", "US", "USD", 1, 110.0, 100.0, None, None, None, None, None),
    ]
    res = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH, "cat", "sch", df_loader=_make_spark_env(spark, ts=ts, gold_bi_rows=null_fx_bi), now_utc=now
    )
    assert res["passed"] is False
    assert res["checks"]["gold_bi_brl_reconciled"] is False or res["checks"]["gold_bi_fx_rates_verified"] is False


def test_a1_dq_gate_fails_when_usd_rate_is_tampered_to_0_3(spark):
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()
    tampered_rate_bi = [
        ("2026-12-20", "BR", "BRL", 1, 220.0, 200.0, "2026-12-20", 1.0, "NATIVE_BRL", 220.0, 200.0),
        ("2026-12-20", "US", "USD", 1, 110.0, 100.0, "2026-12-18", 0.3, "BCB_PTAX_OLINDA", 33.0, 30.0),
    ]
    res = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH, "cat", "sch", df_loader=_make_spark_env(spark, ts=ts, gold_bi_rows=tampered_rate_bi), now_utc=now
    )
    assert res["passed"] is False
    assert res["checks"]["gold_bi_fx_rates_verified"] is False


def test_a1_dq_gate_fails_when_usd_order_has_no_quote_in_fx_table(spark):
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()
    no_usd_quote_bi = [
        ("2026-12-20", "BR", "BRL", 1, 220.0, 200.0, "2026-12-20", 1.0, "NATIVE_BRL", 220.0, 200.0),
        ("2026-12-20", "US", "USD", 1, 110.0, 100.0, None, None, None, None, None),
    ]
    res = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        "cat",
        "sch",
        df_loader=_make_spark_env(spark, ts=ts, gold_bi_rows=no_usd_quote_bi, fx_rows=[]),
        now_utc=now,
    )
    assert res["passed"] is False
    assert res["checks"]["gold_bi_fx_rates_verified"] is False


def test_a2_dq_gate_fails_when_5_of_6_bronze_orders_are_missing_from_silver_and_quarantine(spark):
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()
    bronze_6 = [(f"ORD-{i}", ts) for i in range(1, 7)]
    silver_1 = [("ORD-1", "C1", "h1", "2026-12-20", ts, "BRL", "COMPLETED", 220.0, 20.0, 200.0)]
    gold_1 = [("2026-12-20", "BRL", 1, 220.0, 200.0)]
    bi_1 = [("2026-12-20", "BR", "BRL", 1, 220.0, 200.0, "2026-12-20", 1.0, "NATIVE_BRL", 220.0, 200.0)]
    res = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        "cat",
        "sch",
        df_loader=_make_spark_env(
            spark,
            ts=ts,
            bronze_rows=bronze_6,
            silver_rows=silver_1,
            quarantine_rows=[],
            gold_rows=gold_1,
            gold_bi_rows=bi_1,
        ),
        now_utc=now,
    )
    assert res["passed"] is False
    assert res["checks"]["bronze_orders_accounted"] is False
    assert res["metrics"]["missing_bronze_order_ids_count"] == 5


def test_a2_dq_gate_handles_null_order_id_rows_separately_in_quarantine(spark):
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()
    # 20 linhas na Bronze (19 válidas + 1 com order_id nulo -> quarentena 5%, dentro do limite)
    bronze_rows = [(f"ORD-{i}", ts) for i in range(1, 20)] + [(None, ts)]
    silver_rows = [
        (f"ORD-{i}", f"C{i}", f"h{i}", "2026-12-20", ts, "BRL", "COMPLETED", 100.0, 0.0, 100.0)
        for i in range(1, 20)
    ]
    gold_rows = [("2026-12-20", "BRL", 19, 1900.0, 1900.0)]
    bi_rows = [("2026-12-20", "BR", "BRL", 19, 1900.0, 1900.0, "2026-12-20", 1.0, "NATIVE_BRL", 1900.0, 1900.0)]

    # Caso 1: registro sem order_id SUMIU (não foi para quarentena) -> DEVE REPROVAR
    res_missing_null = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        "cat",
        "sch",
        df_loader=_make_spark_env(
            spark,
            ts=ts,
            bronze_rows=bronze_rows,
            silver_rows=silver_rows,
            quarantine_rows=[],
            gold_rows=gold_rows,
            gold_bi_rows=bi_rows,
        ),
        now_utc=now,
    )
    assert res_missing_null["passed"] is False
    assert res_missing_null["checks"]["bronze_orders_accounted"] is False

    # Caso 2: registro sem order_id foi gravado na quarentena -> DEVE PASSAR
    res_ok = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        "cat",
        "sch",
        df_loader=_make_spark_env(
            spark,
            ts=ts,
            bronze_rows=bronze_rows,
            silver_rows=silver_rows,
            quarantine_rows=[("", "missing_order_id")],
            gold_rows=gold_rows,
            gold_bi_rows=bi_rows,
        ),
        now_utc=now,
    )
    assert res_ok["passed"] is True, res_ok
    assert res_ok["checks"]["bronze_orders_accounted"] is True
