"""Rodada 2 — A2 & A3 (TDD com PySpark local real): testa transformações DataFrame reais de orders_sdp.py e gross_amount nulo/ausente."""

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
        .appName("test-orders-sdp-r2")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def test_simulate_sdp_pipeline_removed_and_dataframe_functions_exported():
    assert not hasattr(orders_sdp, "simulate_sdp_pipeline"), (
        "simulate_sdp_pipeline (cópia em Python) deve ser removida em favor das funções DataFrame reais"
    )
    for fn_name in (
        "build_silver_orders_validated",
        "build_silver_orders_quarantine",
        "build_silver_orders_valid_stream",
        "build_gold_daily_orders_revenue",
        "build_gold_orders_daily",
    ):
        assert callable(getattr(orders_sdp, fn_name, None)), f"orders_sdp.{fn_name} deve existir e ser chamável"


def test_real_spark_sdp_transforms_catch_all_four_mutations_and_null_gross(spark):
    from pyspark.sql.types import DoubleType, StringType, StructField, StructType

    schema = StructType(
        [
            StructField("order_id", StringType(), True),
            StructField("customer_id", StringType(), True),
            StructField("customer_email", StringType(), True),
            StructField("order_date", StringType(), True),
            StructField("updated_at", StringType(), True),
            StructField("currency", StringType(), True),
            StructField("status", StringType(), True),
            StructField("gross_amount", DoubleType(), True),
            StructField("discount_amount", DoubleType(), True),
        ]
    )
    rows = [
        # Válidos COMPLETED (BRL e USD)
        ("ORD-1", "C1", "a@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "brl", "completed", 250.0, 25.0),
        ("ORD-2", "C2", "b@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "USD", "COMPLETED", 100.0, 10.0),
        # Válidos não-COMPLETED (devem ficar na Silver, mas NUNCA entrar na Gold)
        ("ORD-3", "C3", "c@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "BRL", "CANCELLED", 500.0, 0.0),
        ("ORD-4", "C4", "d@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "USD", "REFUNDED", 300.0, 0.0),
        # Inválido: status BOGUS -> quarentena
        ("ORD-BOGUS", "C5", "e@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "BRL", "BOGUS", 200.0, 0.0),
        # Inválido (A3): gross_amount nulo -> quarentena (nunca 0!)
        ("ORD-NULL-GROSS", "C6", "f@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "BRL", "COMPLETED", None, 0.0),
    ]
    bronze_df = spark.createDataFrame(rows, schema=schema)

    validated = orders_sdp.build_silver_orders_validated(bronze_df)
    quarantine = orders_sdp.build_silver_orders_quarantine(validated)
    valid_stream = orders_sdp.build_silver_orders_valid_stream(validated)

    # 1. Quarentena deve conter EXATAMENTE ORD-BOGUS e ORD-NULL-GROSS (sem nenhum pedido válido)
    q_rows = {r["order_id"]: r["_quarantine_reason"] for r in quarantine.collect()}
    assert set(q_rows.keys()) == {"ORD-BOGUS", "ORD-NULL-GROSS"}, f"Quarentena incorreta: {q_rows}"
    assert "invalid_status" in q_rows["ORD-BOGUS"] and "BOGUS" not in q_rows["ORD-BOGUS"]
    assert "gross" in q_rows["ORD-NULL-GROSS"]

    # 2. Valid stream deve conter EXATAMENTE os 4 pedidos válidos, sem customer_email e com SHA-256
    v_rows = {r["order_id"]: r.asDict() for r in valid_stream.collect()}
    assert set(v_rows.keys()) == {"ORD-1", "ORD-2", "ORD-3", "ORD-4"}, f"Valid stream incorreto: {v_rows.keys()}"
    assert "customer_email" not in valid_stream.columns
    assert len(v_rows["ORD-1"]["customer_email_hash"]) == 64

    # 3. Gold deve incluir SOMENTE COMPLETED (ORD-1=225 BRL, ORD-2=90 USD) com receita exata (mutar *10 reprova)
    gold_daily_rev = orders_sdp.build_gold_daily_orders_revenue(valid_stream)
    gold_by_ccy = {r["currency"]: r.asDict() for r in gold_daily_rev.collect()}
    assert set(gold_by_ccy.keys()) == {"BRL", "USD"}
    assert gold_by_ccy["BRL"]["order_count"] == 1
    assert gold_by_ccy["BRL"]["gross_revenue"] == 250.0
    assert gold_by_ccy["BRL"]["net_revenue"] == 225.0
    assert gold_by_ccy["USD"]["order_count"] == 1
    assert gold_by_ccy["USD"]["gross_revenue"] == 100.0
    assert gold_by_ccy["USD"]["net_revenue"] == 90.0

    # 4. gold_orders_daily mapeia BRL->BR e USD->US mantendo exatamente os mesmos totais
    gold_bi = orders_sdp.build_gold_orders_daily(gold_daily_rev)
    bi_by_country = {r["country_code"]: r.asDict() for r in gold_bi.collect()}
    assert bi_by_country["BR"]["net_revenue"] == 225.0
    assert bi_by_country["US"]["net_revenue"] == 90.0


def test_missing_gross_amount_column_is_quarantined_in_both_spark_and_python(spark):
    # Sem coluna gross_amount no DataFrame Spark -> quarentena obrigatória
    no_gross_df = spark.createDataFrame(
        [("ORD-NO-COL", "C1", "a@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "BRL", "COMPLETED", 0.0)],
        ["order_id", "customer_id", "customer_email", "order_date", "updated_at", "currency", "status", "discount_amount"],
    )
    validated = orders_sdp.build_silver_orders_validated(no_gross_df)
    assert orders_sdp.build_silver_orders_valid_stream(validated).count() == 0
    q = orders_sdp.build_silver_orders_quarantine(validated).collect()
    assert len(q) == 1 and "gross" in q[0]["_quarantine_reason"]

    # Em Python (orders_medallion.py): tanto gross_amount=None quanto chave ausente vão para quarentena
    py_split = transform_bronze_to_silver(
        [
            {
                "order_id": "ORD-PY-NULL",
                "customer_id": "C1",
                "order_date": "2026-01-10",
                "currency": "BRL",
                "status": "COMPLETED",
                "gross_amount": None,
                "discount_amount": 0.0,
            },
            {
                "order_id": "ORD-PY-MISSING",
                "customer_id": "C2",
                "order_date": "2026-01-10",
                "currency": "BRL",
                "status": "COMPLETED",
                "discount_amount": 0.0,
            },
        ]
    )
    assert len(py_split.valid_records) == 0
    assert {r["order_id"] for r in py_split.quarantined_records} == {"ORD-PY-NULL", "ORD-PY-MISSING"}


def test_null_or_missing_discount_amount_defaults_to_zero_in_spark_and_python(spark):
    """Decisão A3 confirmada: discount_amount nulo ou ausente equivale a 0.0 (não vai para quarentena)."""
    from pyspark.sql.types import DoubleType, StringType, StructField, StructType

    schema = StructType(
        [
            StructField("order_id", StringType(), True),
            StructField("customer_id", StringType(), True),
            StructField("customer_email", StringType(), True),
            StructField("order_date", StringType(), True),
            StructField("updated_at", StringType(), True),
            StructField("currency", StringType(), True),
            StructField("status", StringType(), True),
            StructField("gross_amount", DoubleType(), True),
            StructField("discount_amount", DoubleType(), True),
        ]
    )
    df_null_disc = spark.createDataFrame(
        [("ORD-DISC-NULL", "C1", "a@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "BRL", "COMPLETED", 200.0, None)],
        schema=schema,
    )
    val_null = orders_sdp.build_silver_orders_validated(df_null_disc)
    assert orders_sdp.build_silver_orders_quarantine(val_null).count() == 0
    valid_null = orders_sdp.build_silver_orders_valid_stream(val_null).collect()
    assert len(valid_null) == 1
    assert valid_null[0]["discount_amount"] == 0.0 and valid_null[0]["net_amount"] == 200.0

    # Sem coluna discount_amount no DataFrame Spark
    df_no_disc = spark.createDataFrame(
        [("ORD-DISC-MISSING", "C2", "b@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "BRL", "COMPLETED", 150.0)],
        ["order_id", "customer_id", "customer_email", "order_date", "updated_at", "currency", "status", "gross_amount"],
    )
    val_miss = orders_sdp.build_silver_orders_validated(df_no_disc)
    assert orders_sdp.build_silver_orders_quarantine(val_miss).count() == 0
    valid_miss = orders_sdp.build_silver_orders_valid_stream(val_miss).collect()
    assert len(valid_miss) == 1
    assert valid_miss[0]["discount_amount"] == 0.0 and valid_miss[0]["net_amount"] == 150.0

    # Equivalência em Python (orders_medallion.py)
    py_split = transform_bronze_to_silver(
        [
            {
                "order_id": "ORD-DISC-NULL",
                "customer_id": "C1",
                "order_date": "2026-01-10",
                "currency": "BRL",
                "status": "COMPLETED",
                "gross_amount": 200.0,
                "discount_amount": None,
            },
            {
                "order_id": "ORD-DISC-MISSING",
                "customer_id": "C2",
                "order_date": "2026-01-10",
                "currency": "BRL",
                "status": "COMPLETED",
                "gross_amount": 150.0,
            },
        ]
    )
    assert len(py_split.quarantined_records) == 0
    by_id = {r["order_id"]: r for r in py_split.valid_records}
    assert by_id["ORD-DISC-NULL"]["discount_amount"] == 0.0 and by_id["ORD-DISC-NULL"]["net_amount"] == 200.0
    assert by_id["ORD-DISC-MISSING"]["discount_amount"] == 0.0 and by_id["ORD-DISC-MISSING"]["net_amount"] == 150.0
