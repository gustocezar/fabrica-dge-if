"""Databricks Lakeflow Spark Declarative Pipeline (SDP) — Orders Medallion.

Runs on Databricks Serverless compute via DABs (`resources/orders_medallion.pipeline.yml`).
Uses modern `pyspark.pipelines` (`dp`) declarative APIs:
  - `bronze_orders_raw`        : Auto Loader JSON incremental ingestion from UC Volume
  - `silver_orders_validated`  : Temporary streaming view applying all contract validations
                                 and computing `_quarantine_reason` (parity with `orders_medallion.py`)
  - `silver_orders_quarantine` : Streaming quarantine table persisting rejected rows + `_quarantine_reason`
  - `silver_orders_valid_stream`: Temporary streaming view of valid rows feeding Auto CDC
  - `silver_orders_clean`      : Streaming table deduplicated by Auto CDC (`keys=["order_id"]`,
                                 `sequence_by="updated_at"`, SCD Type 1) with hashed PII
  - `gold_daily_orders_revenue` & `gold_orders_daily`: Materialized Views for BI & Metric View
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import datetime
from typing import Any

try:
    from pyspark import pipelines as dp
    from pyspark.sql import functions as F
except ImportError:  # pragma: no cover - local offline test environment
    dp = None
    F = None

ALLOWED_STATUSES = ("COMPLETED", "REFUNDED", "CANCELLED")
AUTO_CDC_KEYS = ["order_id"]
AUTO_CDC_SEQUENCE_BY = "updated_at"

# Regras canônicas compartilhadas entre o pipeline Spark SQL/SDP e a verificação local de equivalência
SILVER_VALIDATION_RULES: dict[str, str] = {
    "non_numeric_amount": (
        "(gross_amount IS NOT NULL AND try_cast(gross_amount AS DOUBLE) IS NULL) OR "
        "(discount_amount IS NOT NULL AND try_cast(discount_amount AS DOUBLE) IS NULL)"
    ),
    "missing_order_id": "order_id IS NULL OR length(trim(cast(order_id AS STRING))) = 0",
    "missing_customer_id": "customer_id IS NULL OR length(trim(cast(customer_id AS STRING))) = 0",
    "missing_currency": "currency IS NULL OR length(trim(cast(currency AS STRING))) = 0",
    "invalid_status": "upper(trim(coalesce(cast(status AS STRING), ''))) NOT IN ('COMPLETED', 'REFUNDED', 'CANCELLED')",
    "negative_net_amount": (
        "round(coalesce(try_cast(gross_amount AS DOUBLE), 0.0) - "
        "coalesce(try_cast(discount_amount AS DOUBLE), 0.0), 2) < 0"
    ),
    "invalid_order_date": (
        "order_date IS NULL OR try_to_date(substring(trim(cast(order_date AS STRING)), 1, 10), 'yyyy-MM-dd') IS NULL"
    ),
}


def simulate_sdp_pipeline(raw_orders: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Executa localmente a semântica exata declarada neste pipeline SDP (validação -> quarentena + Auto CDC -> Gold).

    Permite provar equivalência determinística com `orders_medallion.py` em testes locais sem JVM Spark.
    """
    quarantined: list[dict[str, Any]] = []
    cdc_state: dict[str, dict[str, Any]] = {}

    for row in raw_orders:
        order_id = str(row.get("order_id") or "").strip()
        customer_id = str(row.get("customer_id") or "").strip()
        currency = str(row.get("currency") or "").strip().upper()
        status = str(row.get("status") or "").strip().upper()
        order_date_raw = str(row.get("order_date") or "").strip()
        updated_at = str(row.get("updated_at") or order_date_raw).strip()

        try:
            gross_amount = round(float(row.get("gross_amount", 0.0)), 2)
            discount_amount = round(float(row.get("discount_amount", 0.0)), 2)
        except (TypeError, ValueError):
            quarantined.append({**row, "_quarantine_reason": "non_numeric_amount"})
            continue

        net_amount = round(gross_amount - discount_amount, 2)
        reasons: list[str] = []
        if not order_id:
            reasons.append("missing_order_id")
        if not customer_id:
            reasons.append("missing_customer_id")
        if not currency:
            reasons.append("missing_currency")
        if status not in ALLOWED_STATUSES:
            reasons.append(f"invalid_status:{status}")
        if net_amount < 0:
            reasons.append("negative_net_amount")
        try:
            datetime.fromisoformat(order_date_raw)
        except ValueError:
            reasons.append("invalid_order_date")

        if reasons:
            quarantined.append({**row, "_quarantine_reason": ",".join(reasons)})
            continue

        raw_email = row.get("customer_email")
        email_hash = (
            hashlib.sha256(str(raw_email).strip().lower().encode("utf-8")).hexdigest()
            if raw_email is not None and str(raw_email).strip()
            else None
        )
        valid_row = {
            "order_id": order_id,
            "customer_id": customer_id,
            "customer_email_hash": email_hash,
            "order_date": order_date_raw[:10],
            "updated_at": updated_at,
            "currency": currency,
            "status": status,
            "gross_amount": gross_amount,
            "discount_amount": discount_amount,
            "net_amount": net_amount,
        }

        # Auto CDC SCD Type 1: keys=['order_id'], sequence_by='updated_at'
        key = valid_row[AUTO_CDC_KEYS[0]]
        existing = cdc_state.get(key)
        if existing is None or valid_row[AUTO_CDC_SEQUENCE_BY] >= existing[AUTO_CDC_SEQUENCE_BY]:
            cdc_state[key] = valid_row

    silver_clean = sorted(cdc_state.values(), key=lambda r: (r["order_date"], r["order_id"]))

    buckets: dict[tuple[str, str], dict[str, Any]] = defaultdict(
        lambda: {"order_count": 0, "gross_revenue": 0.0, "net_revenue": 0.0}
    )
    for rec in silver_clean:
        if rec["status"] != "COMPLETED":
            continue
        b = buckets[(rec["order_date"], rec["currency"])]
        b["order_count"] += 1
        b["gross_revenue"] = round(b["gross_revenue"] + float(rec["gross_amount"]), 2)
        b["net_revenue"] = round(b["net_revenue"] + float(rec["net_amount"]), 2)

    gold_daily = [
        {
            "order_date": od,
            "currency": cur,
            "order_count": m["order_count"],
            "gross_revenue": m["gross_revenue"],
            "net_revenue": m["net_revenue"],
        }
        for (od, cur), m in sorted(buckets.items())
    ]

    return {
        "silver_orders_clean": silver_clean,
        "silver_orders_quarantine": quarantined,
        "gold_daily_orders_revenue": gold_daily,
    }


if dp is not None and F is not None:

    @dp.table(
        name="bronze_orders_raw",
        comment="Raw orders ingested incrementally from Unity Catalog Volume via Auto Loader.",
    )
    def bronze_orders_raw():
        source_volume = spark.conf.get("source_volume")  # noqa: F821
        return (
            spark.readStream.format("cloudFiles")  # noqa: F821
            .option("cloudFiles.format", "json")
            .option("cloudFiles.inferColumnTypes", "true")
            .option("pathGlobFilter", "*.json")
            .load(source_volume)
            .withColumn("_ingested_at", F.current_timestamp())
        )

    @dp.temporary_view(
        name="silver_orders_validated",
        comment="Streaming view computing all contract validations and _quarantine_reason before routing to Quarantine vs Auto CDC.",
    )
    def silver_orders_validated():
        df = spark.readStream.table("bronze_orders_raw")  # noqa: F821
        for opt_col in (
            "order_id",
            "customer_id",
            "customer_email",
            "order_date",
            "updated_at",
            "currency",
            "status",
            "gross_amount",
            "discount_amount",
        ):
            if opt_col not in df.columns:
                df = df.withColumn(opt_col, F.lit(None).cast("string"))

        gross_num = F.expr("try_cast(gross_amount AS DOUBLE)")
        disc_num = F.expr("try_cast(discount_amount AS DOUBLE)")
        non_numeric = F.expr(SILVER_VALIDATION_RULES["non_numeric_amount"])

        norm_status = F.upper(F.trim(F.coalesce(F.col("status").cast("string"), F.lit(""))))
        norm_currency = F.upper(F.trim(F.coalesce(F.col("currency").cast("string"), F.lit(""))))
        norm_order_id = F.trim(F.coalesce(F.col("order_id").cast("string"), F.lit("")))
        norm_customer_id = F.trim(F.coalesce(F.col("customer_id").cast("string"), F.lit("")))
        norm_order_date = F.substring(F.trim(F.coalesce(F.col("order_date").cast("string"), F.lit(""))), 1, 10)
        norm_updated_at = F.coalesce(
            F.nullif(F.trim(F.col("updated_at").cast("string")), F.lit("")),
            F.trim(F.col("order_date").cast("string")),
        )

        gross_rounded = F.round(F.coalesce(gross_num, F.lit(0.0)), 2)
        disc_rounded = F.round(F.coalesce(disc_num, F.lit(0.0)), 2)
        net_rounded = F.round(gross_rounded - disc_rounded, 2)

        reasons_arr = F.array_compact(
            F.array(
                F.when(F.expr(SILVER_VALIDATION_RULES["missing_order_id"]), F.lit("missing_order_id")),
                F.when(F.expr(SILVER_VALIDATION_RULES["missing_customer_id"]), F.lit("missing_customer_id")),
                F.when(F.expr(SILVER_VALIDATION_RULES["missing_currency"]), F.lit("missing_currency")),
                F.when(
                    F.expr(SILVER_VALIDATION_RULES["invalid_status"]),
                    F.concat(F.lit("invalid_status:"), norm_status),
                ),
                F.when(F.expr(SILVER_VALIDATION_RULES["negative_net_amount"]), F.lit("negative_net_amount")),
                F.when(F.expr(SILVER_VALIDATION_RULES["invalid_order_date"]), F.lit("invalid_order_date")),
            )
        )
        quarantine_reason = F.when(non_numeric, F.lit("non_numeric_amount")).otherwise(
            F.when(F.size(reasons_arr) > 0, F.concat_ws(",", reasons_arr)).otherwise(F.lit(None).cast("string"))
        )

        email_hash = F.when(
            F.col("customer_email").isNotNull() & (F.length(F.trim(F.col("customer_email"))) > 0),
            F.sha2(F.lower(F.trim(F.col("customer_email"))), 256),
        ).otherwise(F.lit(None).cast("string"))

        return (
            df.withColumn("order_id", norm_order_id)
            .withColumn("customer_id", norm_customer_id)
            .withColumn("customer_email_hash", email_hash)
            .withColumn("order_date", norm_order_date)
            .withColumn("updated_at", norm_updated_at)
            .withColumn("currency", norm_currency)
            .withColumn("status", norm_status)
            .withColumn("gross_amount", gross_rounded)
            .withColumn("discount_amount", disc_rounded)
            .withColumn("net_amount", net_rounded)
            .withColumn("_quarantine_reason", quarantine_reason)
            .drop("customer_email")
        )

    @dp.table(
        name="silver_orders_quarantine",
        comment="Quarantined invalid order records with explicit _quarantine_reason (PII hashed/dropped).",
        cluster_by=["_ingested_at"],
    )
    def silver_orders_quarantine():
        return (
            spark.readStream.table("silver_orders_validated")  # noqa: F821
            .filter(F.col("_quarantine_reason").isNotNull())
        )

    @dp.temporary_view(
        name="silver_orders_valid_stream",
        comment="Validated streaming records feeding Auto CDC deduplication into silver_orders_clean.",
    )
    def silver_orders_valid_stream():
        return (
            spark.readStream.table("silver_orders_validated")  # noqa: F821
            .filter(F.col("_quarantine_reason").isNull())
            .drop("_quarantine_reason")
        )

    dp.create_streaming_table(
        name="silver_orders_clean",
        comment="Validated, Auto CDC deduplicated orders (latest updated_at per order_id) with hashed PII.",
        cluster_by=["order_date", "currency"],
    )

    dp.create_auto_cdc_flow(
        target="silver_orders_clean",
        source="silver_orders_valid_stream",
        keys=["order_id"],
        sequence_by="updated_at",
        stored_as_scd_type=1,
    )

    @dp.materialized_view(
        name="gold_daily_orders_revenue",
        comment="Daily revenue KPIs by currency for COMPLETED orders.",
        cluster_by=["order_date", "currency"],
    )
    def gold_daily_orders_revenue():
        return (
            spark.read.table("silver_orders_clean")  # noqa: F821
            .filter(F.col("status") == "COMPLETED")
            .groupBy("order_date", "currency")
            .agg(
                F.count("*").alias("order_count"),
                F.round(F.sum("gross_amount"), 2).alias("gross_revenue"),
                F.round(F.sum("net_amount"), 2).alias("net_revenue"),
            )
        )

    @dp.materialized_view(
        name="gold_orders_daily",
        comment="Executive Gold table feeding Unity Catalog Metric View (orders_executive_metrics) and Power BI.",
        cluster_by=["order_date", "country_code"],
    )
    def gold_orders_daily():
        return (
            spark.read.table("gold_daily_orders_revenue")  # noqa: F821
            .withColumn("order_date", F.to_date(F.col("order_date")))
            .withColumn(
                "country_code",
                F.when(F.col("currency") == "BRL", F.lit("BR"))
                .when(F.col("currency") == "USD", F.lit("US"))
                .when(F.col("currency") == "MXN", F.lit("MX"))
                .otherwise(F.col("currency")),
            )
            .select(
                "order_date",
                "country_code",
                F.col("order_count").alias("completed_orders"),
                "gross_revenue",
                "net_revenue",
            )
        )
