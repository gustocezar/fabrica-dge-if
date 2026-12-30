"""Rodada 5 — A2 (TDD):
`dq_runner.py --mode tables` deve comparar cada `order_id` da Silver com a versão válida
mais recente da Bronze (`updated_at`, `status`, `currency`, `order_date`, `gross_amount`,
`discount_amount`, `net_amount`):
  1. Reprova se a Bronze tiver um cancelamento mais recente do pedido 2 e a Silver mantiver
     a versão antiga (`COMPLETED`).
  2. Reprova se todos os valores brutos da Silver forem multiplicados por 10 em relação à
     Bronze (mesmo com a Gold recalculada a partir dessa Silver adulterada).
  3. Aprova base limpa.
  4. Aprova quando o evento mais recente da Bronze foi para a quarentena e a versão válida
     anterior permanece na Silver.
"""

from __future__ import annotations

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
        .appName("test-r5-a2-bronze-silver-integrity")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    yield session


def _build_medallion_tables(spark, bronze_rows: list[dict], *, fx_rows: list[dict]):
    from pyspark.sql import Window
    from pyspark.sql import functions as F
    from pyspark.sql import types as T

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

    bronze_df = spark.createDataFrame(bronze_rows, schema=bronze_schema)
    fx_df = spark.createDataFrame(fx_rows, schema=fx_schema)
    validated = build_silver_orders_validated(bronze_df)
    quarantine_df = build_silver_orders_quarantine(validated).drop("_ingested_at")
    valid_stream = build_silver_orders_valid_stream(validated).drop("_ingested_at")
    win = Window.partitionBy("order_id").orderBy(F.col("updated_at").desc())
    silver_df = valid_stream.withColumn("_rn", F.row_number().over(win)).filter(F.col("_rn") == 1).drop("_rn")
    gold_df = build_gold_daily_orders_revenue(silver_df)
    gold_bi_df = build_gold_orders_daily(gold_df, fx_daily_df=fx_df)
    return {
        "main.orders_medallion_dev.bronze_orders_raw": bronze_df,
        "main.orders_medallion_dev.silver_orders_clean": silver_df,
        "main.orders_medallion_dev.silver_orders_quarantine": quarantine_df,
        "main.orders_medallion_dev.gold_daily_orders_revenue": gold_df,
        "main.orders_medallion_dev.gold_orders_daily": gold_bi_df,
        "main.reference_fx.bcb_ptax_daily_rates": fx_df,
    }


def _sample_base():
    now = datetime.now(UTC).replace(microsecond=0)
    today_str = (now - timedelta(days=1)).date().isoformat()
    t1 = f"{today_str}T10:00:00Z"
    t2 = f"{today_str}T12:00:00Z"
    fx_rows = [
        {"rate_date": today_str, "country_code": "BR", "currency_code": "BRL", "rate_to_brl": 1.0, "source_name": "NATIVE_BRL"},
        {"rate_date": today_str, "country_code": "US", "currency_code": "USD", "rate_to_brl": 5.5, "source_name": "BCB_PTAX_OLINDA"},
    ]
    bronze_rows = [
        {
            "order_id": "ORD-1",
            "customer_id": "C-1",
            "customer_email": "c1@corp.test",
            "order_date": today_str,
            "updated_at": t1,
            "currency": "BRL",
            "status": "COMPLETED",
            "gross_amount": "100.00",
            "discount_amount": "10.00",
            "_ingested_at": now - timedelta(hours=1),
        },
        {
            "order_id": "ORD-2",
            "customer_id": "C-2",
            "customer_email": "c2@corp.test",
            "order_date": today_str,
            "updated_at": t1,
            "currency": "USD",
            "status": "COMPLETED",
            "gross_amount": "200.00",
            "discount_amount": "20.00",
            "_ingested_at": now - timedelta(hours=1),
        },
    ]
    return now, today_str, t1, t2, bronze_rows, fx_rows


def test_a2_clean_base_passes(spark):
    now, _, _, _, bronze_rows, fx_rows = _sample_base()
    tables = _build_medallion_tables(spark, bronze_rows, fx_rows=fx_rows)
    res = evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="main",
        schema="orders_medallion_dev",
        df_loader=lambda fqn: tables[fqn],
        now_utc=now,
    )
    assert res["passed"] is True, res


def test_a2_missed_newer_bronze_cancellation_fails_dq_gate(spark):
    """Bronze tem cancelamento mais recente do pedido ORD-2, mas Silver mantém versão antiga COMPLETED."""
    now, today_str, _, t2, bronze_rows, fx_rows = _sample_base()
    # Primeiro construímos Silver/Gold com a versão antiga (sem o cancelamento)
    stale_tables = _build_medallion_tables(spark, bronze_rows, fx_rows=fx_rows)

    # Agora adicionamos na Bronze um cancelamento válido mais recente para ORD-2
    bronze_with_cancel = [
        *bronze_rows,
        {
            "order_id": "ORD-2",
            "customer_id": "C-2",
            "customer_email": "c2@corp.test",
            "order_date": today_str,
            "updated_at": t2,
            "currency": "USD",
            "status": "CANCELLED",
            "gross_amount": "200.00",
            "discount_amount": "20.00",
            "_ingested_at": now - timedelta(minutes=10),
        },
    ]
    fresh_tables = _build_medallion_tables(spark, bronze_with_cancel, fx_rows=fx_rows)
    # Bronze atualizada com cancelamento, mas Silver/Gold/Gold BI ficaram desatualizadas
    stale_tables["main.orders_medallion_dev.bronze_orders_raw"] = fresh_tables["main.orders_medallion_dev.bronze_orders_raw"]

    res = evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="main",
        schema="orders_medallion_dev",
        df_loader=lambda fqn: stale_tables[fqn],
        now_utc=now,
    )
    assert res["passed"] is False, f"DQ Gate aprovou cancelamento perdido entre Bronze e Silver: {res}"
    assert res["checks"].get("bronze_silver_latest_values_reconciled") is False


def test_a2_silver_values_multiplied_by_10_with_matching_gold_fails_dq_gate(spark):
    """Valores brutos da Silver multiplicados por 10 em relação à Bronze (com Gold recalculada a partir dela)."""
    from pyspark.sql import functions as F

    now, _, _, _, bronze_rows, fx_rows = _sample_base()
    tables = _build_medallion_tables(spark, bronze_rows, fx_rows=fx_rows)
    tampered_silver = (
        tables["main.orders_medallion_dev.silver_orders_clean"]
        .withColumn("gross_amount", F.round(F.col("gross_amount") * F.lit(10.0), 2))
        .withColumn("net_amount", F.round(F.col("gross_amount") - F.col("discount_amount"), 2))
    )
    tampered_gold = build_gold_daily_orders_revenue(tampered_silver)
    tampered_gold_bi = build_gold_orders_daily(
        tampered_gold, fx_daily_df=tables["main.reference_fx.bcb_ptax_daily_rates"]
    )
    tables["main.orders_medallion_dev.silver_orders_clean"] = tampered_silver
    tables["main.orders_medallion_dev.gold_daily_orders_revenue"] = tampered_gold
    tables["main.orders_medallion_dev.gold_orders_daily"] = tampered_gold_bi

    res = evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="main",
        schema="orders_medallion_dev",
        df_loader=lambda fqn: tables[fqn],
        now_utc=now,
    )
    assert res["passed"] is False, f"DQ Gate aprovou Silver 10x diferente da Bronze: {res}"
    assert res["checks"].get("bronze_silver_latest_values_reconciled") is False


def test_a2_quarantined_newer_bronze_keeps_prior_valid_silver_passing(spark):
    """Se o evento mais recente da Bronze foi para a quarentena, a versão válida anterior na Silver deve passar."""
    now, today_str, t1, t2, bronze_rows, fx_rows = _sample_base()
    # Garantir <= 5% de quarentena (contrato max_quarantine_ratio=0.05): 20 linhas válidas + 1 quarentenada (4.76%)
    extra_valid = [
        {
            "order_id": f"ORD-VALID-{i}",
            "customer_id": f"C-V-{i}",
            "customer_email": f"cv{i}@corp.test",
            "order_date": today_str,
            "updated_at": t1,
            "currency": "BRL",
            "status": "COMPLETED",
            "gross_amount": "100.00",
            "discount_amount": "0.00",
            "_ingested_at": now - timedelta(hours=1),
        }
        for i in range(1, 19)
    ]
    bronze_with_bad_latest = [
        *bronze_rows,
        *extra_valid,
        {
            "order_id": "ORD-2",
            "customer_id": "C-2",
            "customer_email": "c2@corp.test",
            "order_date": today_str,
            "updated_at": t2,
            "currency": "USD",
            "status": "BROKEN_STATUS",
            "gross_amount": "200.00",
            "discount_amount": "20.00",
            "_ingested_at": now - timedelta(minutes=10),
        },
    ]
    tables = _build_medallion_tables(spark, bronze_with_bad_latest, fx_rows=fx_rows)
    res = evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="main",
        schema="orders_medallion_dev",
        df_loader=lambda fqn: tables[fqn],
        now_utc=now,
    )
    assert res["passed"] is True, res
    assert res["checks"].get("bronze_silver_latest_values_reconciled") is True
