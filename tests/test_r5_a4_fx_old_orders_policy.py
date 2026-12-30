"""Rodada 5 — A4 (TDD, Opção 1 aprovada pelo usuário):
1. `bcb_ptax_sync.py` calcula dinamicamente o início do histórico FX pela menor `order_date`
   em moeda estrangeira (expandindo o lookback além de 730 dias automaticamente com folga para fins de semana).
2. Caso exista um pedido em moeda estrangeira anterior ao início da série histórica disponível na API FX,
   `dq_runner.py` NÃO trava o gate permanentemente nem o ignora em silêncio: reporta-o em contagem separada
   explícita (`pre_fx_history_orders_count` e `pre_fx_history_buckets_count`).
3. Pedidos dentro do intervalo coberto pela série histórica FX continuam reprovando se faltarem taxas
   ou se o valor BRL estiver adulterado.
"""

from __future__ import annotations

import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from databricks_factory.metrics import bcb_ptax_sync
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
        .appName("test-r5-a4-fx-old-orders")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    yield session


def test_a4_dynamic_lookback_expands_for_foreign_order_older_than_730_days() -> None:
    ref = date(2026, 12, 28)
    old_usd_date = date(2024, 1, 10)  # > 1080 dias antes de ref
    days = bcb_ptax_sync.resolve_fx_lookback_days(
        default_lookback_days=730,
        min_foreign_order_date=old_usd_date,
        reference_date=ref,
    )
    expected_min = (ref - old_usd_date).days + 7
    assert days >= expected_min, f"Lookback dinâmico deveria expandir para >= {expected_min}d, obtido: {days}d"

    recent_date = date(2026, 10, 1)
    assert (
        bcb_ptax_sync.resolve_fx_lookback_days(
            default_lookback_days=730,
            min_foreign_order_date=recent_date,
            reference_date=ref,
        )
        == 730
    )


def test_a4_pre_fx_history_order_reported_separately_without_locking_gate_while_in_range_missing_still_fails(spark) -> None:
    from pyspark.sql import Window
    from pyspark.sql import functions as F
    from pyspark.sql import types as T

    now = datetime.now(UTC).replace(microsecond=0)
    recent_day = (now - timedelta(days=1)).date().isoformat()
    fx_start_day = (now - timedelta(days=730)).date().isoformat()
    very_old_day = (now - timedelta(days=900)).date().isoformat()  # Anterior ao início da série FX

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

    fx_rows = [
        {"rate_date": fx_start_day, "country_code": "US", "currency_code": "USD", "rate_to_brl": 5.10, "source_name": "BCB_PTAX_OLINDA"},
        {"rate_date": recent_day, "country_code": "US", "currency_code": "USD", "rate_to_brl": 5.50, "source_name": "BCB_PTAX_OLINDA"},
        {"rate_date": recent_day, "country_code": "BR", "currency_code": "BRL", "rate_to_brl": 1.0, "source_name": "NATIVE_BRL"},
    ]
    bronze_rows = [
        {
            "order_id": "ORD-OLD-USD",
            "customer_id": "C-OLD",
            "customer_email": "old@corp.test",
            "order_date": very_old_day,
            "updated_at": f"{very_old_day}T10:00:00Z",
            "currency": "USD",
            "status": "COMPLETED",
            "gross_amount": "100.00",
            "discount_amount": "0.00",
            "_ingested_at": now - timedelta(hours=1),
        },
        {
            "order_id": "ORD-REC-USD",
            "customer_id": "C-REC",
            "customer_email": "rec@corp.test",
            "order_date": recent_day,
            "updated_at": f"{recent_day}T10:00:00Z",
            "currency": "USD",
            "status": "COMPLETED",
            "gross_amount": "200.00",
            "discount_amount": "0.00",
            "_ingested_at": now - timedelta(hours=1),
        },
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
    assert res["metrics"].get("pre_fx_history_orders_count") == 1, res["metrics"]
    assert res["metrics"].get("pre_fx_history_buckets_count") == 1, res["metrics"]

    # Mas um pedido DENTRO do histórico FX sem cotação (ex.: 200 dias atrás, entre fx_start_day e recent_day) DEVE falhar!
    in_range_missing_day = (now - timedelta(days=200)).date().isoformat()
    bronze_in_range_missing = [
        *bronze_rows,
        {
            "order_id": "ORD-IN-RANGE-NO-FX",
            "customer_id": "C-MID",
            "customer_email": "mid@corp.test",
            "order_date": in_range_missing_day,
            "updated_at": f"{in_range_missing_day}T10:00:00Z",
            "currency": "USD",
            "status": "COMPLETED",
            "gross_amount": "150.00",
            "discount_amount": "0.00",
            "_ingested_at": now - timedelta(hours=1),
        },
    ]
    bronze_df2 = spark.createDataFrame(bronze_in_range_missing, schema=bronze_schema)
    val2 = build_silver_orders_validated(bronze_df2)
    q2 = build_silver_orders_quarantine(val2).drop("_ingested_at")
    vs2 = build_silver_orders_valid_stream(val2).drop("_ingested_at")
    s2 = vs2.withColumn("_rn", F.row_number().over(win)).filter(F.col("_rn") == 1).drop("_rn")
    g2 = build_gold_daily_orders_revenue(s2)
    gb2 = build_gold_orders_daily(g2, fx_daily_df=fx_df)
    tables2 = {
        "main.orders_medallion_dev.bronze_orders_raw": bronze_df2,
        "main.orders_medallion_dev.silver_orders_clean": s2,
        "main.orders_medallion_dev.silver_orders_quarantine": q2,
        "main.orders_medallion_dev.gold_daily_orders_revenue": g2,
        "main.orders_medallion_dev.gold_orders_daily": gb2,
        "main.reference_fx.bcb_ptax_daily_rates": fx_df,
    }
    res2 = evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="main",
        schema="orders_medallion_dev",
        df_loader=lambda fqn: tables2[fqn],
        now_utc=now,
    )
    assert res2["passed"] is False, f"Pedido dentro do histórico FX sem taxa recente deveria falhar: {res2}"
