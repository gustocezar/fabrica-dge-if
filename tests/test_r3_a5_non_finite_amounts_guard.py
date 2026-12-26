"""Rodada 3 — A5 (TDD): NaN, Infinity e -Infinity devem ir para quarentena no Spark e Python e reprovar o DQ Gate."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from databricks_factory.pipelines import orders_sdp
from databricks_factory.quality import dq_runner
from databricks_factory.transformations.orders_medallion import transform_bronze_to_silver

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
        .appName("test-r3-a5-non-finite")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def test_a5_spark_and_python_pipeline_quarantine_nan_and_infinities(spark):
    """gross_amount ou discount_amount com NaN, Infinity ou -Infinity devem ir para quarentena nas duas camadas."""
    bad_rows = [
        ("ORD-OK", "C0", "ok@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "BRL", "COMPLETED", "270.0", "0.0"),
        ("ORD-NAN", "C1", "a@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "BRL", "COMPLETED", "NaN", "0.0"),
        ("ORD-INF", "C2", "b@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "BRL", "COMPLETED", "Infinity", "0.0"),
        ("ORD-NINF", "C3", "c@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "BRL", "COMPLETED", "-Infinity", "0.0"),
        ("ORD-DISC-NAN", "C4", "d@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "BRL", "COMPLETED", "100.0", "NaN"),
        ("ORD-DISC-INF", "C5", "e@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "BRL", "COMPLETED", "100.0", "-Infinity"),
    ]
    df = spark.createDataFrame(
        bad_rows,
        ["order_id", "customer_id", "customer_email", "order_date", "updated_at", "currency", "status", "gross_amount", "discount_amount"],
    )
    validated = orders_sdp.build_silver_orders_validated(df)
    valid_ids = {r["order_id"] for r in orders_sdp.build_silver_orders_valid_stream(validated).collect()}
    q_ids = {r["order_id"] for r in orders_sdp.build_silver_orders_quarantine(validated).collect()}

    assert valid_ids == {"ORD-OK"}, f"Valores não finitos passaram para a Silver no Spark: {valid_ids}"
    assert q_ids == {"ORD-NAN", "ORD-INF", "ORD-NINF", "ORD-DISC-NAN", "ORD-DISC-INF"}

    # Python (orders_medallion.py)
    py_input = [
        {"order_id": r[0], "customer_id": r[1], "customer_email": r[2], "order_date": r[3], "updated_at": r[4], "currency": r[5], "status": r[6], "gross_amount": r[7], "discount_amount": r[8]}
        for r in bad_rows
    ]
    py_res = transform_bronze_to_silver(py_input)
    assert [r["order_id"] for r in py_res.valid_records] == ["ORD-OK"]
    assert {r["order_id"] for r in py_res.quarantined_records} == {"ORD-NAN", "ORD-INF", "ORD-NINF", "ORD-DISC-NAN", "ORD-DISC-INF"}


def test_a5_dq_gate_rejects_nan_and_infinity_in_reconcile_and_tables_mode(spark):
    """_reconcile_buckets e evaluate_tables_contract devem reprovar quando Gold tiver NaN/Infinity (mesmo se Gold BI for 270.0)."""
    for bad_val in (float("nan"), float("inf"), float("-inf")):
        ok, mismatches = dq_runner._reconcile_buckets(
            {("2026-12-20", "BRL"): bad_val},
            {("2026-12-20", "BRL"): 270.0},
            0.001,
        )
        assert ok is False, f"_reconcile_buckets aprovou valor não finito {bad_val} vs 270.0!"
        assert len(mismatches) == 1

        ok_same, _ = dq_runner._reconcile_buckets(
            {("2026-12-20", "BRL"): bad_val},
            {("2026-12-20", "BRL"): bad_val},
            0.001,
        )
        assert ok_same is False, f"_reconcile_buckets aprovou {bad_val} vs {bad_val}!"

    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()

    bronze_df = spark.createDataFrame([(f"ORD-{i}", ts) for i in range(1, 21)], ["order_id", "_ingested_at"])
    silver_df = spark.createDataFrame(
        [("ORD-1", "C1", "hash1", "2026-12-20", ts, "BRL", "COMPLETED", float("nan"), 0.0, float("nan"))],
        ["order_id", "customer_id", "customer_email_hash", "order_date", "updated_at", "currency", "status", "gross_amount", "discount_amount", "net_amount"],
    )
    gold_df = spark.createDataFrame(
        [("2026-12-20", "BRL", 1, float("nan"), float("nan"))],
        ["order_date", "currency", "order_count", "gross_revenue", "net_revenue"],
    )
    gold_bi_df = spark.createDataFrame(
        [("2026-12-20", "BR", 1, 270.0, 270.0)],
        ["order_date", "country_code", "completed_orders", "gross_revenue", "net_revenue"],
    )
    quarantine_df = spark.createDataFrame([("BAD-1", "non_finite_amount")], ["order_id", "_quarantine_reason"])

    dfs = {
        "cat.sch.bronze_orders_raw": bronze_df,
        "cat.sch.silver_orders_clean": silver_df,
        "cat.sch.gold_daily_orders_revenue": gold_df,
        "cat.sch.gold_orders_daily": gold_bi_df,
        "cat.sch.silver_orders_quarantine": quarantine_df,
    }
    res = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="cat",
        schema="sch",
        df_loader=lambda fqn: dfs[fqn],
        now_utc=now,
    )
    assert res["passed"] is False, f"DQ Gate aprovou Gold em NaN com Gold BI em 270.00: {res}"
    assert res["checks"].get("no_non_finite_amounts") is False or res["checks"]["gold_bi_reconciled"] is False
