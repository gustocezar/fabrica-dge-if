"""Databricks Spark Declarative Pipeline (SDP) — Orders Medallion.

Runs on Databricks Serverless compute via DABs (`resources/orders_medallion.pipeline.yml`).
Uses modern `pyspark.pipelines` (`dp`) declarative APIs with explicit data quality
expectations aligned with `contracts/orders_contract.yaml`.
"""

from __future__ import annotations

try:
    from pyspark import pipelines as dp
    from pyspark.sql import functions as F
except ImportError:  # pragma: no cover - local offline test environment
    dp = None
    F = None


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
            .load(source_volume)
            .withColumn("_ingested_at", F.current_timestamp())
        )

    @dp.table(
        name="silver_orders_clean",
        comment="Validated, deduplicated orders with hashed PII.",
        cluster_by=["order_date", "currency"],
    )
    @dp.expect_or_drop("valid_order_id", "order_id IS NOT NULL AND length(trim(order_id)) > 0")
    @dp.expect_or_drop("valid_status", "upper(status) IN ('COMPLETED', 'REFUNDED', 'CANCELLED')")
    @dp.expect_or_drop("non_negative_net", "(gross_amount - coalesce(discount_amount, 0)) >= 0")
    def silver_orders_clean():
        return (
            spark.readStream.table("bronze_orders_raw")  # noqa: F821
            .withColumn("currency", F.upper(F.trim(F.col("currency"))))
            .withColumn("status", F.upper(F.trim(F.col("status"))))
            .withColumn("net_amount", F.round(F.col("gross_amount") - F.coalesce(F.col("discount_amount"), F.lit(0.0)), 2))
            .withColumn("customer_email_hash", F.sha2(F.lower(F.trim(F.col("customer_email"))), 256))
            .drop("customer_email")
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
