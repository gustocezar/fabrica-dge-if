"""TDD tests for Rodada 6 A6: Truncated FX table within mandatory 730d window MUST FAIL DQ gate, and pre-730d count must appear in weekly report and BI app."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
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
WEEKLY_SCRIPT = REPO_ROOT / "scripts" / "generate-weekly-status.py"
BI_SERVER = REPO_ROOT / "apps" / "orders_bi_app" / "server" / "index.mjs"
BI_APP_TSX = REPO_ROOT / "apps" / "orders_bi_app" / "src" / "App.tsx"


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
        .appName("test-r6-a6-fx-730d-truncation")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    yield session


def test_r6_a6_truncated_fx_table_today_only_fails_for_2_day_old_usd_order_in_spark(spark) -> None:
    """With FX table reduced to TODAY only, a USD order from 2 days ago has null BRL/FX and MUST FAIL the gate."""
    from pyspark.sql import Window
    from pyspark.sql import functions as F
    from pyspark.sql import types as T

    now = datetime.now(UTC).replace(microsecond=0)
    today_iso = now.date().isoformat()
    two_days_ago_iso = (now - timedelta(days=2)).date().isoformat()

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

    # FX table truncated to TODAY ONLY!
    fx_rows = [
        {"rate_date": today_iso, "country_code": "US", "currency_code": "USD", "rate_to_brl": 5.50, "source_name": "BCB_PTAX_OLINDA"},
        {"rate_date": today_iso, "country_code": "BR", "currency_code": "BRL", "rate_to_brl": 1.0, "source_name": "NATIVE_BRL"},
    ]
    bronze_rows = [
        {
            "order_id": "ORD-USD-2D-AGO",
            "customer_id": "C-1",
            "customer_email": "c1@corp.test",
            "order_date": two_days_ago_iso,
            "updated_at": f"{two_days_ago_iso}T10:00:00Z",
            "currency": "USD",
            "status": "COMPLETED",
            "gross_amount": "200.00",
            "discount_amount": "0.00",
            "_ingested_at": now - timedelta(hours=1),
        },
        {
            "order_id": "ORD-USD-TODAY",
            "customer_id": "C-2",
            "customer_email": "c2@corp.test",
            "order_date": today_iso,
            "updated_at": f"{today_iso}T09:00:00Z",
            "currency": "USD",
            "status": "COMPLETED",
            "gross_amount": "100.00",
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
    assert res["passed"] is False, f"Tabela FX truncada (só hoje) com pedido USD de 2 dias atrás DEVE reprovar: {res}"
    assert res["metrics"]["pre_fx_history_orders_count"] == 0, (
        "Pedido de 2 dias atrás está DENTRO dos 730 dias obrigatórios e NÃO pode ser contado como pre_fx_history"
    )
    assert res["metrics"]["brl_mismatch_count"] >= 1 or res["metrics"]["fx_rate_mismatch_count"] >= 1


def test_r6_a6_order_older_than_730_days_still_exempt_and_counted_separately_in_spark(spark) -> None:
    """Orders strictly older than 730 days with null FX/BRL remain accepted and counted in pre_fx_history_orders_count."""
    from pyspark.sql import Window
    from pyspark.sql import functions as F
    from pyspark.sql import types as T

    now = datetime.now(UTC).replace(microsecond=0)
    today_iso = now.date().isoformat()
    old_800d_iso = (now - timedelta(days=800)).date().isoformat()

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
        {"rate_date": today_iso, "country_code": "US", "currency_code": "USD", "rate_to_brl": 5.50, "source_name": "BCB_PTAX_OLINDA"},
    ]
    bronze_rows = [
        {
            "order_id": "ORD-USD-800D",
            "customer_id": "C-OLD",
            "customer_email": "old@corp.test",
            "order_date": old_800d_iso,
            "updated_at": f"{old_800d_iso}T10:00:00Z",
            "currency": "USD",
            "status": "COMPLETED",
            "gross_amount": "150.00",
            "discount_amount": "0.00",
            "_ingested_at": now - timedelta(hours=1),
        },
        {
            "order_id": "ORD-USD-NOW",
            "customer_id": "C-NOW",
            "customer_email": "now@corp.test",
            "order_date": today_iso,
            "updated_at": f"{today_iso}T09:00:00Z",
            "currency": "USD",
            "status": "COMPLETED",
            "gross_amount": "100.00",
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
    assert res["metrics"]["pre_fx_history_orders_count"] == 1


def test_r6_a6_weekly_status_and_bi_app_surface_pre_fx_history_count() -> None:
    spec = importlib.util.spec_from_file_location("gen_weekly_r6_a6", WEEKLY_SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    data = mod.collect_weekly_data(REPO_ROOT, days=7)
    data["dq"].setdefault("metrics", {})["pre_fx_history_orders_count"] = 3
    md = mod.render_technical_markdown(data)
    html_out = mod.render_executive_html(data)
    assert "pre_fx_history_orders_count" in md or "730" in md
    assert "3" in md
    assert "730" in html_out

    # BI app API exposes preFxHistoryOrdersCount & UI renders it
    node_script = f"""
import {{ buildCurrencyAggregation }} from '{BI_SERVER.as_posix()}';
const agg = buildCurrencyAggregation(
  [
    {{ country: 'BR', currency: 'BRL', gross: 100, net: 90, orders: 2, grossBrl: 100, netBrl: 90, preFxHistoryOrders: 0 }},
    {{ country: 'US', currency: 'USD', gross: 50, net: 45, orders: 1, grossBrl: 250, netBrl: 225, preFxHistoryOrders: 4 }},
  ],
  null,
  0,
  {{ demoMode: false }}
);
console.log(JSON.stringify({{ count: agg.preFxHistoryOrdersCount, notice: agg.preFxHistoryNotice }}));
"""
    proc = subprocess.run(["node", "-e", node_script], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    parsed = json.loads(proc.stdout)
    assert parsed["count"] == 4
    assert parsed["notice"] and "730" in parsed["notice"]

    app_tsx = BI_APP_TSX.read_text(encoding="utf-8")
    assert "preFxHistoryOrdersCount" in app_tsx
