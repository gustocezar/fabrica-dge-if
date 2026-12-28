"""Rodada 5 — A6 (TDD):
1. E-mail em `order_id` (ex.: `"joao@x.com"`) vai para a quarentena com ID mascarado
   (`email_sha256:<16>`) em Spark e em Python — nunca chega em texto claro à Silver.
2. Conferência Bronze ↔ Silver/Quarentena em `dq_runner.py` alinha o mesmo ID mascarado.
3. Valores de `status` fora da allowlist (ex.: telefone `"+55 11 99999-8888"`) NUNCA são
   gravados em texto claro na quarentena (substituídos por `"INVALID_STATUS"`).
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from databricks_factory.pipelines.orders_sdp import (
    build_gold_daily_orders_revenue,
    build_gold_orders_daily,
    build_silver_orders_quarantine,
    build_silver_orders_valid_stream,
    build_silver_orders_validated,
)
from databricks_factory.quality.dq_runner import evaluate_tables_contract
from databricks_factory.transformations.orders_medallion import hash_pii, transform_bronze_to_silver

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = REPO_ROOT / "src" / "databricks_factory" / "contracts" / "orders_contract.yaml"


def _ensure_java_home() -> None:
    if os.environ.get("JAVA_HOME"):
        return
    for candidate in (
        "/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home",
        "/usr/local/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home",
        "/usr/lib/jvm/java-17-openjdk-amd64",
    ):
        if Path(candidate).exists():
            os.environ["JAVA_HOME"] = candidate
            return


@pytest.fixture(scope="module")
def spark():
    _ensure_java_home()
    from pyspark.sql import SparkSession

    session = (
        SparkSession.builder.master("local[1]")
        .appName("test-r5-a6-order-id-email-status")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    yield session


def test_a6_python_quarantines_email_order_id_masked_and_sanitizes_phone_status() -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    day = (now - timedelta(days=1)).date().isoformat()
    ts = f"{day}T10:00:00Z"

    split = transform_bronze_to_silver(
        [
            {
                "order_id": "ORD-OK-1",
                "customer_id": "C-1",
                "customer_email": "ok@corp.test",
                "order_date": day,
                "updated_at": ts,
                "currency": "BRL",
                "status": "COMPLETED",
                "gross_amount": 100.0,
                "discount_amount": 0.0,
            },
            {
                "order_id": "joao@x.com",
                "customer_id": "C-2",
                "customer_email": "c2@corp.test",
                "order_date": day,
                "updated_at": ts,
                "currency": "BRL",
                "status": "COMPLETED",
                "gross_amount": 150.0,
                "discount_amount": 0.0,
            },
            {
                "order_id": "ORD-PHONE-STATUS",
                "customer_id": "C-3",
                "customer_email": "c3@corp.test",
                "order_date": day,
                "updated_at": ts,
                "currency": "BRL",
                "status": "+55 11 99999-8888",
                "gross_amount": 200.0,
                "discount_amount": 0.0,
            },
        ],
        reference_now=now,
    )

    assert [r["order_id"] for r in split.valid_records] == ["ORD-OK-1"], (
        f"order_id com e-mail não pode entrar na Silver: {split.valid_records}"
    )
    assert len(split.quarantined_records) == 2

    expected_masked_id = f"email_sha256:{(hash_pii('joao@x.com') or '')[:16]}"
    q_serialized = json.dumps(split.quarantined_records, ensure_ascii=False)
    assert "joao@x.com" not in q_serialized, f"E-mail vazou em texto claro na quarentena Python: {q_serialized}"
    assert "+55 11 99999-8888" not in q_serialized, f"Telefone em status vazou em texto claro na quarentena Python: {q_serialized}"

    q_by_id = {r["order_id"]: r for r in split.quarantined_records}
    assert expected_masked_id in q_by_id, f"ID mascarado esperado {expected_masked_id}, obtido: {q_by_id}"
    assert "invalid_order_id" in str(q_by_id[expected_masked_id]["_quarantine_reason"])

    phone_row = q_by_id["ORD-PHONE-STATUS"]
    assert phone_row["status"] == "INVALID_STATUS", f"Status fora da allowlist deveria ser INVALID_STATUS: {phone_row}"


def test_a6_spark_quarantines_email_order_id_masked_sanitizes_status_and_passes_dq_gate(spark) -> None:
    from pyspark.sql import Window
    from pyspark.sql import functions as F
    from pyspark.sql import types as T

    now = datetime.now(UTC).replace(microsecond=0)
    day = (now - timedelta(days=1)).date().isoformat()
    ts = f"{day}T10:00:00Z"

    bronze_schema = T.StructType(
        [
            T.StructField("order_id", T.StringType(), True),
            T.StructField("customer_id", T.StringType(), True),
            T.StructField("customer_email", T.StringType(), True),
            T.StructField("order_date", T.StringType(), True),
            T.StructField("updated_at", T.StringType(), True),
            T.StructField("currency", T.StringType(), True),
            T.StructField("status", T.StringType(), True),
            T.StructField("gross_amount", T.StringType(), True),
            T.StructField("discount_amount", T.StringType(), True),
            T.StructField("_ingested_at", T.TimestampType(), True),
        ]
    )
    fx_schema = T.StructType(
        [
            T.StructField("rate_date", T.StringType(), True),
            T.StructField("country_code", T.StringType(), True),
            T.StructField("currency_code", T.StringType(), True),
            T.StructField("rate_to_brl", T.DoubleType(), True),
            T.StructField("source_name", T.StringType(), True),
        ]
    )

    # 40 válidos + 2 quarentenados = 4.76% <= 5% (contrato max_quarantine_ratio=0.05)
    bronze_rows = [
        {
            "order_id": f"ORD-OK-{i}",
            "customer_id": f"C-{i}",
            "customer_email": f"c{i}@corp.test",
            "order_date": day,
            "updated_at": ts,
            "currency": "BRL",
            "status": "COMPLETED",
            "gross_amount": "100.00",
            "discount_amount": "0.00",
            "_ingested_at": now - timedelta(hours=1),
        }
        for i in range(1, 41)
    ] + [
        {
            "order_id": "joao@x.com",
            "customer_id": "C-EMAIL",
            "customer_email": "cemail@corp.test",
            "order_date": day,
            "updated_at": ts,
            "currency": "BRL",
            "status": "COMPLETED",
            "gross_amount": "150.00",
            "discount_amount": "0.00",
            "_ingested_at": now - timedelta(hours=1),
        },
        {
            "order_id": "ORD-PHONE-STATUS",
            "customer_id": "C-PHONE",
            "customer_email": "cphone@corp.test",
            "order_date": day,
            "updated_at": ts,
            "currency": "BRL",
            "status": "+55 11 99999-8888",
            "gross_amount": "200.00",
            "discount_amount": "0.00",
            "_ingested_at": now - timedelta(hours=1),
        },
    ]
    fx_rows = [
        {"rate_date": day, "country_code": "BR", "currency_code": "BRL", "rate_to_brl": 1.0, "source_name": "NATIVE_BRL"}
    ]

    bronze_df = spark.createDataFrame(bronze_rows, schema=bronze_schema)
    fx_df = spark.createDataFrame(fx_rows, schema=fx_schema)
    validated = build_silver_orders_validated(bronze_df)
    quarantine_df = build_silver_orders_quarantine(validated).drop("_ingested_at")
    valid_stream = build_silver_orders_valid_stream(validated).drop("_ingested_at")
    win = Window.partitionBy("order_id").orderBy(F.col("updated_at").desc())
    silver_df = valid_stream.withColumn("_rn", F.row_number().over(win)).filter(F.col("_rn") == 1).drop("_rn")
    gold_df = build_gold_daily_orders_revenue(silver_df)
    gold_bi_df = build_gold_orders_daily(gold_df, fx_daily_df=fx_df)

    silver_ids = {r["order_id"] for r in silver_df.select("order_id").collect()}
    assert "joao@x.com" not in silver_ids, "E-mail em order_id chegou à Silver em Spark!"
    assert len(silver_ids) == 40

    q_rows = [r.asDict() for r in quarantine_df.collect()]
    q_text = json.dumps(q_rows, default=str, ensure_ascii=False)
    assert "joao@x.com" not in q_text, f"E-mail vazou na quarentena Spark: {q_text}"
    assert "+55 11 99999-8888" not in q_text, f"Telefone em status vazou na quarentena Spark: {q_text}"

    expected_masked_id = f"email_sha256:{(hash_pii('joao@x.com') or '')[:16]}"
    q_by_id = {r["order_id"]: r for r in q_rows}
    assert expected_masked_id in q_by_id
    assert q_by_id["ORD-PHONE-STATUS"]["status"] == "INVALID_STATUS"

    tables = {
        "main.orders_medallion_dev.bronze_orders_raw": bronze_df,
        "main.orders_medallion_dev.silver_orders_clean": silver_df,
        "main.orders_medallion_dev.silver_orders_quarantine": quarantine_df,
        "main.orders_medallion_dev.gold_daily_orders_revenue": gold_df,
        "main.orders_medallion_dev.gold_orders_daily": gold_bi_df,
        "main.reference_fx.bcb_ptax_daily_rates": fx_df,
    }
    res = evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="main",
        schema="orders_medallion_dev",
        df_loader=lambda fqn: tables[fqn],
        now_utc=now,
    )
    assert res["passed"] is True, res
    assert res["checks"]["bronze_orders_accounted"] is True
    assert res["checks"]["bronze_silver_latest_values_reconciled"] is True
