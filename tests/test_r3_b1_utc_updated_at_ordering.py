"""Rodada 3 — B1 (TDD): updated_at convertido para timestamp UTC na deduplicação e valores inválidos ('ontem') em quarentena."""

from __future__ import annotations

import os
from datetime import UTC, datetime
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
        .appName("test-r3-b1-utc-updated-at")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def test_b1_timezone_offset_beats_earlier_utc_and_invalid_updated_at_is_quarantined(spark):
    """2026-12-20T09:00:00-03:00 (=12:00Z) deve vencer 2026-12-20T10:00:00Z; 'ontem' vai para quarentena em Spark e Python."""
    rows = [
        ("ORD-TZ", "C1", "a@ex.com", "2026-12-20", "2026-12-20T10:00:00Z", "BRL", "COMPLETED", 100.0, 0.0),
        ("ORD-TZ", "C1", "a@ex.com", "2026-12-20", "2026-12-20T09:00:00-03:00", "BRL", "COMPLETED", 250.0, 0.0),
        ("ORD-BAD-TS", "C2", "b@ex.com", "2026-12-20", "ontem", "BRL", "COMPLETED", 999.0, 0.0),
    ]
    df = spark.createDataFrame(
        rows,
        ["order_id", "customer_id", "customer_email", "order_date", "updated_at", "currency", "status", "gross_amount", "discount_amount"],
    )
    validated = orders_sdp.build_silver_orders_validated(df)
    q_ids = {r["order_id"]: r["_quarantine_reason"] for r in orders_sdp.build_silver_orders_quarantine(validated).collect()}
    valid = orders_sdp.build_silver_orders_valid_stream(validated)

    # 'ontem' deve ir para quarentena no Spark
    assert "ORD-BAD-TS" in q_ids and "updated_at" in q_ids["ORD-BAD-TS"], (
        f"updated_at='ontem' deveria ir para quarentena no Spark: q={q_ids}"
    )

    # No Spark, o tipo de updated_at deve ser timestamp (ordem temporal UTC, não texto)
    dtype_map = dict(valid.dtypes)
    assert dtype_map["updated_at"] in ("timestamp", "timestamp_ntz"), (
        f"updated_at no Spark precisa ser timestamp para Auto CDC, mas é {dtype_map['updated_at']}"
    )

    # Ordenando por updated_at DESC (mesma semântica do Auto CDC), a versão de 09:00-03:00 (250.0) deve vencer
    winner = valid.orderBy(valid["updated_at"].desc()).first()
    assert winner["net_amount"] == pytest.approx(250.0), (
        f"2026-12-20T09:00:00-03:00 (12:00Z) perdeu para 10:00Z no Spark! Vencedor: {winner}"
    )

    # Mesma validação em Python (orders_medallion.py)
    py_res = transform_bronze_to_silver(
        [
            {"order_id": "ORD-TZ", "customer_id": "C1", "order_date": "2026-12-20", "updated_at": "2026-12-20T10:00:00Z", "currency": "BRL", "status": "COMPLETED", "gross_amount": 100.0, "discount_amount": 0.0},
            {"order_id": "ORD-TZ", "customer_id": "C1", "order_date": "2026-12-20", "updated_at": "2026-12-20T09:00:00-03:00", "currency": "BRL", "status": "COMPLETED", "gross_amount": 250.0, "discount_amount": 0.0},
            {"order_id": "ORD-BAD-TS", "customer_id": "C2", "order_date": "2026-12-20", "updated_at": "ontem", "currency": "BRL", "status": "COMPLETED", "gross_amount": 999.0, "discount_amount": 0.0},
        ]
    )
    assert [r["order_id"] for r in py_res.valid_records] == ["ORD-TZ"]
    assert py_res.valid_records[0]["net_amount"] == pytest.approx(250.0), (
        f"2026-12-20T09:00:00-03:00 perdeu para 10:00Z no Python: {py_res.valid_records[0]}"
    )
    assert datetime.fromisoformat(py_res.valid_records[0]["updated_at"]).astimezone(UTC) == datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
    assert [r["order_id"] for r in py_res.quarantined_records] == ["ORD-BAD-TS"]
