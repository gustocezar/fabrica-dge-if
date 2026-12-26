"""Rodada 3 — B2 (TDD): order_date com lixo ('2026-12-20garbage'), gross_amount < 0 e discount_amount < 0 devem ir para quarentena em Spark e Python."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from databricks_factory.pipelines import orders_sdp
from databricks_factory.transformations.orders_medallion import transform_bronze_to_silver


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
        .appName("test-r3-b2-date-and-negative-amounts")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def test_b2_garbage_order_date_and_negative_gross_or_discount_are_quarantined_in_spark_and_python(spark):
    rows = [
        ("ORD-OK", "C0", "ok@ex.com", "2026-12-20", "2026-12-20T10:00:00Z", "BRL", "COMPLETED", 100.0, 10.0),
        ("ORD-GARBAGE-DATE", "C1", "a@ex.com", "2026-12-20garbage", "2026-12-20T10:00:00Z", "BRL", "COMPLETED", 100.0, 0.0),
        ("ORD-NEG-DISC", "C2", "b@ex.com", "2026-12-20", "2026-12-20T10:00:00Z", "BRL", "COMPLETED", 100.0, -10.0),
        # gross=-10, discount=-20 => net=+10 (>=0!), mas ambos negativos devem ir para quarentena!
        ("ORD-BOTH-NEG", "C3", "c@ex.com", "2026-12-20", "2026-12-20T10:00:00Z", "BRL", "COMPLETED", -10.0, -20.0),
    ]
    df = spark.createDataFrame(
        rows,
        ["order_id", "customer_id", "customer_email", "order_date", "updated_at", "currency", "status", "gross_amount", "discount_amount"],
    )
    validated = orders_sdp.build_silver_orders_validated(df)
    valid_ids = {r["order_id"] for r in orders_sdp.build_silver_orders_valid_stream(validated).collect()}
    q_ids = {r["order_id"] for r in orders_sdp.build_silver_orders_quarantine(validated).collect()}

    assert valid_ids == {"ORD-OK"}, f"Registros inválidos passaram no Spark: {valid_ids}"
    assert q_ids == {"ORD-GARBAGE-DATE", "ORD-NEG-DISC", "ORD-BOTH-NEG"}

    py_input = [
        {"order_id": r[0], "customer_id": r[1], "customer_email": r[2], "order_date": r[3], "updated_at": r[4], "currency": r[5], "status": r[6], "gross_amount": r[7], "discount_amount": r[8]}
        for r in rows
    ]
    py_res = transform_bronze_to_silver(py_input)
    assert [r["order_id"] for r in py_res.valid_records] == ["ORD-OK"]
    assert {r["order_id"] for r in py_res.quarantined_records} == {"ORD-GARBAGE-DATE", "ORD-NEG-DISC", "ORD-BOTH-NEG"}
