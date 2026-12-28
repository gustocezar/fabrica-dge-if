"""Rodada 4 — A3 & A4 (TDD com PySpark real + DABs YAML):
A3: build_gold_orders_daily aplica idade máxima de cotação (padrão 7 dias) no join as-of;
    cotação de 332 dias atrás (02/01 para pedido em 30/11) gera valor BRL nulo e reprova no DQ Gate.
A4: orders_medallion_orchestrator (resources/orders_quality_job.job.yml) encadeia a task
    de câmbio (bcb_ptax_sync.py) antes da task SDP via depends_on.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import yaml

from databricks_factory.pipelines.orders_sdp import build_gold_orders_daily
from databricks_factory.quality import dq_runner

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = REPO_ROOT / "src" / "databricks_factory" / "contracts" / "orders_contract.yaml"
ORCHESTRATOR_JOB_PATH = REPO_ROOT / "resources" / "orders_quality_job.job.yml"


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
        .appName("test-r4-a3-a4-fx-age")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def test_a3_stale_332_day_fx_quote_produces_null_brl_and_fails_dq_gate(spark):
    gold_daily = spark.createDataFrame(
        [("2026-11-30", "USD", 1, 100.0, 100.0)],
        ["order_date", "currency", "order_count", "gross_revenue", "net_revenue"],
    )
    fx_daily = spark.createDataFrame(
        [("2026-01-02", "USD", 5.40, "BCB_PTAX_OLINDA")],
        ["rate_date", "currency_code", "rate_to_brl", "source_name"],
    )
    out = build_gold_orders_daily(gold_daily, fx_daily_df=fx_daily)
    row = out.collect()[0]
    assert row["fx_rate_to_brl"] is None, f"Cotação de 332 dias atrás não pode ser usada: {row}"
    assert row["fx_rate_date"] is None
    assert row["gross_revenue_brl"] is None
    assert row["net_revenue_brl"] is None

    # Confirma que o DQ Gate reprova a Gold BI resultante
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    ts = (now - timedelta(hours=1)).isoformat()
    bronze_df = spark.createDataFrame([("ORD-1", ts)], ["order_id", "_ingested_at"])
    silver_df = spark.createDataFrame(
        [("ORD-1", "C1", "h1", "2026-11-30", ts, "USD", "COMPLETED", 100.0, 0.0, 100.0)],
        ["order_id", "customer_id", "customer_email_hash", "order_date", "updated_at", "currency", "status", "gross_amount", "discount_amount", "net_amount"],
    )
    from pyspark.sql.types import StringType, StructField, StructType

    q_df = spark.createDataFrame(
        [],
        schema=StructType([StructField("order_id", StringType(), True), StructField("_quarantine_reason", StringType(), True)]),
    )
    dfs = {
        "cat.sch.bronze_orders_raw": bronze_df,
        "cat.sch.silver_orders_clean": silver_df,
        "cat.sch.silver_orders_quarantine": q_df,
        "cat.sch.gold_daily_orders_revenue": gold_daily,
        "cat.sch.gold_orders_daily": out,
        "cat.reference_fx.bcb_ptax_daily_rates": fx_daily,
    }
    res = dq_runner.evaluate_tables_contract(CONTRACT_PATH, "cat", "sch", df_loader=lambda f: dfs[f], now_utc=now)
    assert res["passed"] is False
    assert res["checks"]["gold_bi_fx_rates_verified"] is False


def test_a3_recent_weekend_fx_quote_within_7_days_is_applied(spark):
    gold_daily = spark.createDataFrame(
        [("2026-11-30", "USD", 1, 100.0, 90.0)],
        ["order_date", "currency", "order_count", "gross_revenue", "net_revenue"],
    )
    fx_daily = spark.createDataFrame(
        [
            ("2026-01-02", "USD", 5.40, "BCB_PTAX_OLINDA"),
            ("2026-11-27", "USD", 5.80, "BCB_PTAX_OLINDA"),
        ],
        ["rate_date", "currency_code", "rate_to_brl", "source_name"],
    )
    out = build_gold_orders_daily(gold_daily, fx_daily_df=fx_daily)
    row = out.collect()[0]
    assert float(row["fx_rate_to_brl"]) == pytest.approx(5.80)
    assert str(row["fx_rate_date"]) == "2026-11-27"
    assert float(row["net_revenue_brl"]) == pytest.approx(522.0)


def test_a4_orders_medallion_orchestrator_runs_fx_sync_before_sdp_pipeline():
    doc = yaml.safe_load(ORCHESTRATOR_JOB_PATH.read_text(encoding="utf-8"))
    tasks = doc["resources"]["jobs"]["orders_medallion_orchestrator"]["tasks"]
    by_key = {t["task_key"]: t for t in tasks}

    fx_tasks = [
        t for t in tasks
        if "bcb_ptax_sync.py" in str((t.get("spark_python_task") or {}).get("python_file", ""))
    ]
    assert fx_tasks, "orders_medallion_orchestrator deve incluir task de sincronização FX (bcb_ptax_sync.py)"
    fx_key = fx_tasks[0]["task_key"]

    sdp_task = by_key["run_orders_sdp"]
    sdp_deps = [d["task_key"] for d in (sdp_task.get("depends_on") or [])]
    assert fx_key in sdp_deps, (
        f"run_orders_sdp deve depender da task de câmbio '{fx_key}' via depends_on (atual: {sdp_deps})"
    )

    dq_deps = [d["task_key"] for d in (by_key["run_data_quality_gate"].get("depends_on") or [])]
    assert "run_orders_sdp" in dq_deps
