"""Rodada 4 — A5 (TDD em PySpark real + Python):
- updated_at exige formato ISO completo (rejeita "12:30" e "2026" em Spark e Python);
- Limite de data futura em updated_at ("9999-12-31T00:00:00Z") e order_date ("2099-01-01");
- _quarantine_reason nunca copia o valor bruto recebido;
- Textos com formato de e-mail em status, currency e customer_id são mascarados em Silver e Quarentena.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from databricks_factory.pipelines.orders_sdp import (
    build_silver_orders_quarantine,
    build_silver_orders_valid_stream,
    build_silver_orders_validated,
)
from databricks_factory.transformations.orders_medallion import transform_bronze_to_silver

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
        .appName("test-r4-a5-dates-pii")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def _base_order(**overrides):
    row = {
        "order_id": "ORD-1",
        "customer_id": "CUST-1",
        "customer_email": "ok@empresa.com",
        "order_date": "2026-12-20",
        "updated_at": "2026-12-20T10:00:00Z",
        "currency": "BRL",
        "status": "COMPLETED",
        "gross_amount": 100.0,
        "discount_amount": 10.0,
    }
    row.update(overrides)
    return row


@pytest.mark.parametrize(
    "case_name,overrides",
    [
        ("partial_time_updated_at", {"order_id": "ORD-T1", "updated_at": "12:30"}),
        ("year_only_updated_at", {"order_id": "ORD-T2", "updated_at": "2026"}),
        ("far_future_updated_at", {"order_id": "ORD-T3", "updated_at": "9999-12-31T00:00:00Z"}),
        ("far_future_order_date", {"order_id": "ORD-T4", "order_date": "2099-01-01", "updated_at": "2026-12-20T10:00:00Z"}),
    ],
)
def test_a5_partial_or_future_dates_and_updated_at_are_quarantined_in_spark_and_python(spark, case_name, overrides):
    row = _base_order(**overrides)

    # Python
    py_res = transform_bronze_to_silver([row])
    assert len(py_res.valid_records) == 0, f"Python aceitou {case_name}: {py_res.valid_records}"
    assert len(py_res.quarantined_records) == 1, f"Python não quarentenou {case_name}"

    # Spark
    df = spark.createDataFrame([row])
    validated = build_silver_orders_validated(df)
    valid_rows = build_silver_orders_valid_stream(validated).collect()
    q_rows = build_silver_orders_quarantine(validated).collect()
    assert len(valid_rows) == 0, f"Spark aceitou {case_name}: {valid_rows}"
    assert len(q_rows) == 1, f"Spark não quarentenou {case_name}"


def test_a5_email_in_status_currency_and_customer_id_is_masked_and_never_in_quarantine_reason(spark):
    rows = [
        _base_order(order_id="ORD-E1", status="alice@corp.com"),
        _base_order(order_id="ORD-E2", currency="bob@corp.com"),
        _base_order(order_id="ORD-E3", customer_id="carol@corp.com"),
    ]
    leaked_tokens = ("alice@corp.com", "bob@corp.com", "carol@corp.com", "ALICE@CORP.COM", "BOB@CORP.COM", "CAROL@CORP.COM")

    # Python
    py_res = transform_bronze_to_silver(rows)
    assert len(py_res.quarantined_records) == 2
    assert len(py_res.valid_records) == 1
    for rec in py_res.valid_records + py_res.quarantined_records:
        serialized = " ".join(str(v) for v in rec.values())
        for tok in leaked_tokens:
            assert tok not in serialized, f"E-mail vazou em texto claro no Python: {rec}"

    # Spark
    df = spark.createDataFrame(rows)
    validated = build_silver_orders_validated(df)
    valid_rows = [r.asDict() for r in build_silver_orders_valid_stream(validated).collect()]
    q_rows = [r.asDict() for r in build_silver_orders_quarantine(validated).collect()]
    assert len(q_rows) == 2
    assert len(valid_rows) == 1
    for rec in valid_rows + q_rows:
        serialized = " ".join(str(v) for v in rec.values())
        for tok in leaked_tokens:
            assert tok not in serialized, f"E-mail vazou em texto claro no Spark: {rec}"
