"""Rodada 3 — A6 (TDD): select explícito das colunas permitidas na Silver e quarentena (bloqueando customer_phone e _rescued_data) + DQ Gate."""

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
        .appName("test-r3-a6-pii-allowlist")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def test_a6_silver_and_quarantine_drop_phone_rescued_data_and_extra_columns_in_spark_and_python(spark):
    """customer_phone, _rescued_data com {'Customer_Email':'x@y.com'} e colunas extras NÃO podem chegar à Silver nem à quarentena."""
    bronze_df = spark.createDataFrame(
        [
            (
                "ORD-OK",
                "C1",
                "real@ex.com",
                "+55-11-99999-0000",
                '{"Customer_Email":"x@y.com"}',
                "secret-cpf",
                "2026-01-10",
                "2026-01-10T10:00:00Z",
                "BRL",
                "COMPLETED",
                100.0,
                0.0,
            ),
            (
                "ORD-BAD",
                "C2",
                "bad@ex.com",
                "+55-11-88888-1111",
                '{"Customer_Email":"leak@y.com"}',
                "secret-cpf-2",
                "2026-01-10",
                "2026-01-10T10:00:00Z",
                "BRL",
                "BOGUS",
                100.0,
                0.0,
            ),
        ],
        [
            "order_id",
            "customer_id",
            "customer_email",
            "customer_phone",
            "_rescued_data",
            "customer_cpf",
            "order_date",
            "updated_at",
            "currency",
            "status",
            "gross_amount",
            "discount_amount",
        ],
    )
    validated = orders_sdp.build_silver_orders_validated(bronze_df)
    silver_valid = orders_sdp.build_silver_orders_valid_stream(validated)
    quarantine = orders_sdp.build_silver_orders_quarantine(validated)

    forbidden = {"customer_email", "customer_phone", "_rescued_data", "customer_cpf"}
    assert not (set(silver_valid.columns) & forbidden), f"Vazamento de colunas na Silver Spark: {silver_valid.columns}"
    assert not (set(quarantine.columns) & forbidden), f"Vazamento de colunas na Quarentena Spark: {quarantine.columns}"

    # Python (orders_medallion.py) também não pode vazar PII nem colunas extras na quarentena ou na Silver
    py_res = transform_bronze_to_silver(
        [
            {
                "order_id": "ORD-OK",
                "customer_id": "C1",
                "customer_email": "real@ex.com",
                "customer_phone": "+55-11-99999-0000",
                "_rescued_data": '{"Customer_Email":"x@y.com"}',
                "order_date": "2026-01-10",
                "updated_at": "2026-01-10T10:00:00Z",
                "currency": "BRL",
                "status": "COMPLETED",
                "gross_amount": 100.0,
                "discount_amount": 0.0,
            },
            {
                "order_id": "ORD-BAD",
                "customer_id": "C2",
                "customer_email": "bad@ex.com",
                "customer_phone": "+55-11-88888-1111",
                "_rescued_data": '{"Customer_Email":"leak@y.com"}',
                "order_date": "2026-01-10",
                "updated_at": "2026-01-10T10:00:00Z",
                "currency": "BRL",
                "status": "BOGUS",
                "gross_amount": 100.0,
                "discount_amount": 0.0,
            },
        ]
    )
    assert len(py_res.valid_records) == 1 and len(py_res.quarantined_records) == 1
    assert not (set(py_res.valid_records[0].keys()) & forbidden)
    assert not (set(py_res.quarantined_records[0].keys()) & forbidden), (
        f"Vazamento na quarentena Python: {py_res.quarantined_records[0]}"
    )


def test_a6_dq_gate_rejects_unexpected_columns_in_silver_and_in_quarantine(spark):
    """DQ Gate deve reprovar coluna fora da lista permitida (ex.: customer_phone ou _rescued_data) na Silver E na quarentena."""
    now = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()

    bronze_df = spark.createDataFrame([(f"ORD-{i}", ts) for i in range(1, 21)], ["order_id", "_ingested_at"])
    clean_silver = spark.createDataFrame(
        [("ORD-1", "C1", "hash1", "2026-12-20", ts, "BRL", "COMPLETED", 100.0, 0.0, 100.0)],
        ["order_id", "customer_id", "customer_email_hash", "order_date", "updated_at", "currency", "status", "gross_amount", "discount_amount", "net_amount"],
    )
    silver_with_phone = spark.createDataFrame(
        [("ORD-1", "C1", "hash1", "+55-11-99999", "2026-12-20", ts, "BRL", "COMPLETED", 100.0, 0.0, 100.0)],
        ["order_id", "customer_id", "customer_email_hash", "customer_phone", "order_date", "updated_at", "currency", "status", "gross_amount", "discount_amount", "net_amount"],
    )
    gold_df = spark.createDataFrame([("2026-12-20", "BRL", 1, 100.0, 100.0)], ["order_date", "currency", "order_count", "gross_revenue", "net_revenue"])
    gold_bi_df = spark.createDataFrame([("2026-12-20", "BR", 1, 100.0, 100.0)], ["order_date", "country_code", "completed_orders", "gross_revenue", "net_revenue"])
    clean_q = spark.createDataFrame([("BAD-1", "invalid_status:BAD")], ["order_id", "_quarantine_reason"])
    q_with_rescued = spark.createDataFrame(
        [("BAD-1", "invalid_status:BAD", '{"Customer_Email":"x@y.com"}')],
        ["order_id", "_quarantine_reason", "_rescued_data"],
    )

    # Caso 1: customer_phone na Silver -> REPROVA
    dfs_silver_leak = {
        "cat.sch.bronze_orders_raw": bronze_df,
        "cat.sch.silver_orders_clean": silver_with_phone,
        "cat.sch.gold_daily_orders_revenue": gold_df,
        "cat.sch.gold_orders_daily": gold_bi_df,
        "cat.sch.silver_orders_quarantine": clean_q,
    }
    res1 = dq_runner.evaluate_tables_contract(CONTRACT_PATH, "cat", "sch", df_loader=lambda f: dfs_silver_leak[f], now_utc=now)
    assert res1["passed"] is False, f"DQ Gate aprovou customer_phone na Silver: {res1}"
    assert res1["checks"]["no_raw_pii_in_silver_or_gold"] is False

    # Caso 2: _rescued_data na Quarentena -> REPROVA
    dfs_q_leak = {
        "cat.sch.bronze_orders_raw": bronze_df,
        "cat.sch.silver_orders_clean": clean_silver,
        "cat.sch.gold_daily_orders_revenue": gold_df,
        "cat.sch.gold_orders_daily": gold_bi_df,
        "cat.sch.silver_orders_quarantine": q_with_rescued,
    }
    res2 = dq_runner.evaluate_tables_contract(CONTRACT_PATH, "cat", "sch", df_loader=lambda f: dfs_q_leak[f], now_utc=now)
    assert res2["passed"] is False, f"DQ Gate aprovou _rescued_data na Quarentena: {res2}"
    assert res2["checks"]["no_raw_pii_in_silver_or_gold"] is False
