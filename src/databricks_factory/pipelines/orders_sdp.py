"""Databricks Lakeflow Spark Declarative Pipeline (SDP) — Orders Medallion.

Runs on Databricks Serverless compute via DABs (`resources/orders_medallion.pipeline.yml`).
Uses modern `pyspark.pipelines` (`dp`) declarative APIs backed by testable DataFrame functions:
  - `bronze_orders_raw`         : Auto Loader JSON incremental ingestion from UC Volume
  - `silver_orders_validated`   : `build_silver_orders_validated(df)`
  - `silver_orders_quarantine`  : `build_silver_orders_quarantine(df)`
  - `silver_orders_valid_stream`: `build_silver_orders_valid_stream(df)`
  - `silver_orders_clean`       : Streaming table deduplicated by Auto CDC (`keys=["order_id"]`,
                                  `sequence_by="updated_at"`, SCD Type 1) with hashed PII
  - `gold_daily_orders_revenue` : `build_gold_daily_orders_revenue(df)`
  - `gold_orders_daily`         : `build_gold_orders_daily(df)`
"""

from __future__ import annotations

try:
    from pyspark import pipelines as dp
except ImportError:  # pragma: no cover - local Spark test environment without Lakeflow dp
    dp = None

try:
    from pyspark.sql import DataFrame, Window
    from pyspark.sql import functions as F
except ImportError:  # pragma: no cover - environment without pyspark
    DataFrame = object  # type: ignore[misc, assignment]
    Window = None  # type: ignore[assignment]
    F = None

ALLOWED_STATUSES = ("COMPLETED", "REFUNDED", "CANCELLED")
ALLOWED_CURRENCIES = ("BRL", "USD", "MXN")
AUTO_CDC_KEYS = ["order_id"]
AUTO_CDC_SEQUENCE_BY = "updated_at"
DEFAULT_MAX_FX_AGE_DAYS = 7
ISO_DATE_OR_TS_SQL_REGEX = (
    "^[0-9]{4}-[0-9]{2}-[0-9]{2}"
    "([T ][0-9]{2}:[0-9]{2}:[0-9]{2}(\\\\.[0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})?)?$"
)
ISO_DATE_OR_TS_JAVA_REGEX = (
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}"
    r"([T ][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})?)?$"
)
EMAIL_JAVA_REGEX = r"(?i)[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"

# Regras canônicas executadas diretamente no Spark SQL pelo pipeline
SILVER_VALIDATION_RULES: dict[str, str] = {
    "missing_gross_amount": "gross_amount IS NULL OR length(trim(cast(gross_amount AS STRING))) = 0",
    "non_numeric_amount": (
        "(gross_amount IS NOT NULL AND try_cast(gross_amount AS DOUBLE) IS NULL) OR "
        "(discount_amount IS NOT NULL AND try_cast(discount_amount AS DOUBLE) IS NULL)"
    ),
    "non_finite_amount": (
        "(try_cast(gross_amount AS DOUBLE) IS NOT NULL AND "
        "(isnan(try_cast(gross_amount AS DOUBLE)) OR abs(try_cast(gross_amount AS DOUBLE)) = double('Infinity'))) OR "
        "(try_cast(discount_amount AS DOUBLE) IS NOT NULL AND "
        "(isnan(try_cast(discount_amount AS DOUBLE)) OR abs(try_cast(discount_amount AS DOUBLE)) = double('Infinity')))"
    ),
    "missing_order_id": "order_id IS NULL OR length(trim(cast(order_id AS STRING))) = 0",
    "invalid_order_id_pii": f"trim(coalesce(cast(order_id AS STRING), '')) RLIKE '{EMAIL_JAVA_REGEX}'",
    "missing_customer_id": "customer_id IS NULL OR length(trim(cast(customer_id AS STRING))) = 0",
    "missing_currency": "currency IS NULL OR length(trim(cast(currency AS STRING))) = 0",
    "unsupported_currency": (
        "currency IS NOT NULL AND length(trim(cast(currency AS STRING))) > 0 AND "
        "upper(trim(cast(currency AS STRING))) NOT IN ('BRL', 'USD', 'MXN')"
    ),
    "invalid_status": "upper(trim(coalesce(cast(status AS STRING), ''))) NOT IN ('COMPLETED', 'REFUNDED', 'CANCELLED')",
    "negative_gross_amount": "round(try_cast(gross_amount AS DOUBLE), 2) < 0",
    "negative_discount_amount": "round(coalesce(try_cast(discount_amount AS DOUBLE), 0.0), 2) < 0",
    "negative_net_amount": (
        "round(try_cast(gross_amount AS DOUBLE) - "
        "coalesce(try_cast(discount_amount AS DOUBLE), 0.0), 2) < 0"
    ),
    "invalid_order_date": (
        f"order_date IS NULL OR "
        f"NOT (trim(cast(order_date AS STRING)) RLIKE '{ISO_DATE_OR_TS_SQL_REGEX}') OR "
        f"try_cast(substring(trim(cast(order_date AS STRING)), 1, 10) AS DATE) IS NULL"
    ),
    "future_order_date": (
        "try_cast(substring(trim(cast(order_date AS STRING)), 1, 10) AS DATE) > date_add(current_date(), 1)"
    ),
    "invalid_updated_at": (
        f"coalesce(nullif(trim(cast(updated_at AS STRING)), ''), trim(cast(order_date AS STRING))) IS NULL OR "
        f"NOT (coalesce(nullif(trim(cast(updated_at AS STRING)), ''), trim(cast(order_date AS STRING))) RLIKE '{ISO_DATE_OR_TS_SQL_REGEX}') OR "
        f"try_cast(coalesce(nullif(trim(cast(updated_at AS STRING)), ''), trim(cast(order_date AS STRING))) AS TIMESTAMP) IS NULL"
    ),
    "future_updated_at": (
        f"(coalesce(nullif(trim(cast(updated_at AS STRING)), ''), trim(cast(order_date AS STRING))) RLIKE '{ISO_DATE_OR_TS_SQL_REGEX}') AND "
        f"try_cast(coalesce(nullif(trim(cast(updated_at AS STRING)), ''), trim(cast(order_date AS STRING))) AS TIMESTAMP) > "
        f"(current_timestamp() + INTERVAL 1 DAY)"
    ),
}

REQUIRED_BRONZE_COLUMNS = (
    "order_id",
    "customer_id",
    "customer_email",
    "order_date",
    "updated_at",
    "currency",
    "status",
    "gross_amount",
    "discount_amount",
)

SILVER_ALLOWED_COLUMNS = (
    "order_id",
    "customer_id",
    "customer_email_hash",
    "order_date",
    "updated_at",
    "currency",
    "status",
    "gross_amount",
    "discount_amount",
    "net_amount",
)

QUARANTINE_ALLOWED_COLUMNS = (*SILVER_ALLOWED_COLUMNS, "_quarantine_reason")


def build_silver_orders_validated(bronze_df: DataFrame) -> DataFrame:
    """Aplica todas as regras do contrato sobre o DataFrame Bronze, mascara PII e gera `_quarantine_reason`."""
    df = bronze_df
    for opt_col in REQUIRED_BRONZE_COLUMNS:
        if opt_col not in df.columns:
            df = df.withColumn(opt_col, F.lit(None).cast("string"))

    gross_num = F.expr("try_cast(gross_amount AS DOUBLE)")
    disc_num = F.expr("try_cast(discount_amount AS DOUBLE)")
    missing_gross = F.expr(SILVER_VALIDATION_RULES["missing_gross_amount"])
    non_numeric = F.expr(SILVER_VALIDATION_RULES["non_numeric_amount"])
    non_finite = F.expr(SILVER_VALIDATION_RULES["non_finite_amount"])

    norm_status_raw = F.upper(F.trim(F.coalesce(F.col("status").cast("string"), F.lit(""))))
    norm_currency_raw = F.upper(F.trim(F.coalesce(F.col("currency").cast("string"), F.lit(""))))
    norm_order_id_raw = F.trim(F.coalesce(F.col("order_id").cast("string"), F.lit("")))
    norm_customer_id_raw = F.trim(F.coalesce(F.col("customer_id").cast("string"), F.lit("")))

    # A5 + A6: Mascarar e-mails em order_id/customer_id/currency e nunca gravar status fora da allowlist em texto claro
    norm_order_id = F.when(
        norm_order_id_raw.rlike(EMAIL_JAVA_REGEX),
        F.concat(F.lit("email_sha256:"), F.substring(F.sha2(F.lower(norm_order_id_raw), 256), 1, 16)),
    ).otherwise(norm_order_id_raw)
    norm_customer_id = F.when(
        norm_customer_id_raw.rlike(f"^{EMAIL_JAVA_REGEX}$"),
        F.concat(F.lit("email_sha256:"), F.substring(F.sha2(F.lower(norm_customer_id_raw), 256), 1, 16)),
    ).otherwise(F.regexp_replace(norm_customer_id_raw, EMAIL_JAVA_REGEX, "[REDACTED_EMAIL]"))
    norm_status = F.when(
        norm_status_raw.isin(list(ALLOWED_STATUSES)),
        norm_status_raw,
    ).otherwise(F.lit("INVALID_STATUS"))
    norm_currency = F.regexp_replace(norm_currency_raw, EMAIL_JAVA_REGEX, "[REDACTED_EMAIL]")

    norm_order_date = F.substring(F.trim(F.coalesce(F.col("order_date").cast("string"), F.lit(""))), 1, 10)
    raw_effective_updated = F.expr(
        "coalesce(nullif(trim(cast(updated_at AS STRING)), ''), trim(cast(order_date AS STRING)))"
    )
    norm_updated_at = F.when(
        raw_effective_updated.rlike(ISO_DATE_OR_TS_JAVA_REGEX),
        F.expr(
            "try_cast(coalesce(nullif(trim(cast(updated_at AS STRING)), ''), trim(cast(order_date AS STRING))) AS TIMESTAMP)"
        ),
    ).otherwise(F.lit(None).cast("timestamp"))

    gross_rounded = F.when(non_finite, F.lit(None).cast("double")).otherwise(F.round(gross_num, 2))
    disc_rounded = F.when(non_finite, F.lit(None).cast("double")).otherwise(F.round(F.coalesce(disc_num, F.lit(0.0)), 2))
    net_rounded = F.when(non_finite, F.lit(None).cast("double")).otherwise(F.round(gross_rounded - disc_rounded, 2))

    # A5: _quarantine_reason usa códigos categóricos fixos (nunca copia valor bruto recebido)
    reasons_arr = F.array_compact(
        F.array(
            F.when(missing_gross, F.lit("missing_gross_amount")),
            F.when(F.expr(SILVER_VALIDATION_RULES["missing_order_id"]), F.lit("missing_order_id")),
            F.when(F.expr(SILVER_VALIDATION_RULES["invalid_order_id_pii"]), F.lit("invalid_order_id_pii")),
            F.when(F.expr(SILVER_VALIDATION_RULES["missing_customer_id"]), F.lit("missing_customer_id")),
            F.when(F.expr(SILVER_VALIDATION_RULES["missing_currency"]), F.lit("missing_currency")),
            F.when(F.expr(SILVER_VALIDATION_RULES["unsupported_currency"]), F.lit("unsupported_currency")),
            F.when(F.expr(SILVER_VALIDATION_RULES["invalid_status"]), F.lit("invalid_status")),
            F.when(F.expr(SILVER_VALIDATION_RULES["negative_gross_amount"]), F.lit("negative_gross_amount")),
            F.when(F.expr(SILVER_VALIDATION_RULES["negative_discount_amount"]), F.lit("negative_discount_amount")),
            F.when(F.expr(SILVER_VALIDATION_RULES["negative_net_amount"]), F.lit("negative_net_amount")),
            F.when(F.expr(SILVER_VALIDATION_RULES["invalid_order_date"]), F.lit("invalid_order_date")),
            F.when(F.expr(SILVER_VALIDATION_RULES["future_order_date"]), F.lit("future_order_date")),
            F.when(F.expr(SILVER_VALIDATION_RULES["invalid_updated_at"]), F.lit("invalid_updated_at")),
            F.when(F.expr(SILVER_VALIDATION_RULES["future_updated_at"]), F.lit("future_updated_at")),
        )
    )
    quarantine_reason = (
        F.when(non_numeric, F.lit("non_numeric_amount"))
        .when(non_finite, F.lit("non_finite_amount"))
        .otherwise(
            F.when(F.size(reasons_arr) > 0, F.concat_ws(",", reasons_arr)).otherwise(F.lit(None).cast("string"))
        )
    )

    email_hash = F.when(
        F.col("customer_email").isNotNull() & (F.length(F.trim(F.col("customer_email"))) > 0),
        F.sha2(F.lower(F.trim(F.col("customer_email"))), 256),
    ).otherwise(F.lit(None).cast("string"))

    projected_cols = list(QUARANTINE_ALLOWED_COLUMNS)
    if "_ingested_at" in df.columns:
        projected_cols.append("_ingested_at")

    return (
        df.withColumn("_quarantine_reason", quarantine_reason)
        .withColumn("order_id", norm_order_id)
        .withColumn("customer_id", norm_customer_id)
        .withColumn("customer_email_hash", email_hash)
        .withColumn("order_date", norm_order_date)
        .withColumn("updated_at", norm_updated_at)
        .withColumn("currency", norm_currency)
        .withColumn("status", norm_status)
        .withColumn("gross_amount", gross_rounded)
        .withColumn("discount_amount", disc_rounded)
        .withColumn("net_amount", net_rounded)
        .select(*projected_cols)
    )


def build_silver_orders_quarantine(validated_df: DataFrame) -> DataFrame:
    """Seleciona exclusivamente registros inválidos e apenas colunas da allowlist de quarentena."""
    cols = [c for c in (*QUARANTINE_ALLOWED_COLUMNS, "_ingested_at") if c in validated_df.columns]
    return validated_df.filter(F.col("_quarantine_reason").isNotNull()).select(*cols)


def build_silver_orders_valid_stream(validated_df: DataFrame) -> DataFrame:
    """Seleciona exclusivamente registros válidos e apenas colunas da allowlist de Silver (sem PII ou _rescued_data)."""
    cols = [c for c in (*SILVER_ALLOWED_COLUMNS, "_ingested_at") if c in validated_df.columns]
    return validated_df.filter(F.col("_quarantine_reason").isNull()).select(*cols)


def build_gold_daily_orders_revenue(silver_df: DataFrame) -> DataFrame:
    """Agrega apenas pedidos COMPLETED por `(order_date, currency)` para a tabela Gold diária."""
    return (
        silver_df.filter(F.col("status") == "COMPLETED")
        .groupBy("order_date", "currency")
        .agg(
            F.count("*").alias("order_count"),
            F.round(F.sum("gross_amount"), 2).alias("gross_revenue"),
            F.round(F.sum("net_amount"), 2).alias("net_revenue"),
        )
    )


def build_gold_orders_daily(
    gold_daily_df: DataFrame,
    fx_daily_df: DataFrame | None = None,
    max_fx_age_days: int = DEFAULT_MAX_FX_AGE_DAYS,
) -> DataFrame:
    """Projeta a tabela Gold executiva (`gold_orders_daily`) com câmbio histórico por data do pedido.

    Regras A1 + A3 (taxa da data do pedido com idade máxima governada):
      - Para cada `(order_date, currency)`, seleciona a cotação com a maior `rate_date <= order_date`
        dentro da janela máxima `datediff(order_date, rate_date) <= max_fx_age_days` (padrão 7 dias).
      - Novas cotações futuras não alteram pedidos de datas anteriores.
      - Se não houver cotação `<= order_date` dentro do limite de idade para moeda estrangeira,
        `fx_rate_to_brl`, `fx_rate_date` e os valores em BRL ficam `NULL` e o DQ Gate reprova.
    """
    base = (
        gold_daily_df.withColumn("order_date", F.to_date(F.col("order_date")))
        .withColumn("currency_code", F.upper(F.trim(F.col("currency").cast("string"))))
        .withColumn(
            "country_code",
            F.when(F.col("currency_code") == "BRL", F.lit("BR"))
            .when(F.col("currency_code") == "USD", F.lit("US"))
            .when(F.col("currency_code") == "MXN", F.lit("MX"))
            .otherwise(F.col("currency_code")),
        )
        .select(
            "order_date",
            "country_code",
            "currency_code",
            F.col("order_count").alias("completed_orders"),
            "gross_revenue",
            "net_revenue",
        )
    )

    if fx_daily_df is None:
        return (
            base.withColumn(
                "fx_rate_date",
                F.when(F.col("currency_code") == "BRL", F.col("order_date")).otherwise(F.lit(None).cast("date")),
            )
            .withColumn(
                "fx_rate_to_brl",
                F.when(F.col("currency_code") == "BRL", F.lit(1.0)).otherwise(F.lit(None).cast("double")),
            )
            .withColumn(
                "fx_source",
                F.when(F.col("currency_code") == "BRL", F.lit("NATIVE_BRL")).otherwise(F.lit(None).cast("string")),
            )
            .withColumn(
                "gross_revenue_brl",
                F.when(F.col("fx_rate_to_brl").isNotNull(), F.round(F.col("gross_revenue") * F.col("fx_rate_to_brl"), 2))
                .otherwise(F.lit(None).cast("double")),
            )
            .withColumn(
                "net_revenue_brl",
                F.when(F.col("fx_rate_to_brl").isNotNull(), F.round(F.col("net_revenue") * F.col("fx_rate_to_brl"), 2))
                .otherwise(F.lit(None).cast("double")),
            )
        )

    fx_clean = (
        fx_daily_df.select(
            F.to_date(F.col("rate_date")).alias("_fx_rate_date"),
            F.upper(F.trim(F.col("currency_code").cast("string"))).alias("_fx_currency_code"),
            F.col("rate_to_brl").cast("double").alias("_fx_rate_to_brl"),
            F.col("source_name").cast("string").alias("_fx_source_name"),
        )
        .filter(
            F.col("_fx_rate_date").isNotNull()
            & F.col("_fx_rate_to_brl").isNotNull()
            & (~F.isnan(F.col("_fx_rate_to_brl")))
            & (F.col("_fx_rate_to_brl") > 0)
        )
    )

    joined = base.alias("g").join(
        fx_clean.alias("fx"),
        (F.col("g.currency_code") == F.col("fx._fx_currency_code"))
        & (F.col("fx._fx_rate_date") <= F.col("g.order_date"))
        & (F.datediff(F.col("g.order_date"), F.col("fx._fx_rate_date")) <= F.lit(int(max_fx_age_days))),
        how="left",
    )

    win = Window.partitionBy("g.order_date", "g.currency_code").orderBy(F.col("fx._fx_rate_date").desc_nulls_last())
    as_of = joined.withColumn("_fx_rn", F.row_number().over(win)).filter(F.col("_fx_rn") == 1)

    resolved_rate_date = F.coalesce(
        F.col("fx._fx_rate_date"),
        F.when(F.col("g.currency_code") == "BRL", F.col("g.order_date")).otherwise(F.lit(None).cast("date")),
    )
    resolved_rate = F.coalesce(
        F.col("fx._fx_rate_to_brl"),
        F.when(F.col("g.currency_code") == "BRL", F.lit(1.0)).otherwise(F.lit(None).cast("double")),
    )
    resolved_source = F.coalesce(
        F.col("fx._fx_source_name"),
        F.when(F.col("g.currency_code") == "BRL", F.lit("NATIVE_BRL")).otherwise(F.lit(None).cast("string")),
    )

    return as_of.select(
        F.col("g.order_date").alias("order_date"),
        F.col("g.country_code").alias("country_code"),
        F.col("g.currency_code").alias("currency_code"),
        F.col("g.completed_orders").alias("completed_orders"),
        F.col("g.gross_revenue").alias("gross_revenue"),
        F.col("g.net_revenue").alias("net_revenue"),
        resolved_rate_date.alias("fx_rate_date"),
        resolved_rate.alias("fx_rate_to_brl"),
        resolved_source.alias("fx_source"),
        F.when(resolved_rate.isNotNull(), F.round(F.col("g.gross_revenue") * resolved_rate, 2))
        .otherwise(F.lit(None).cast("double"))
        .alias("gross_revenue_brl"),
        F.when(resolved_rate.isNotNull(), F.round(F.col("g.net_revenue") * resolved_rate, 2))
        .otherwise(F.lit(None).cast("double"))
        .alias("net_revenue_brl"),
    )


if dp is not None:  # pragma: no cover - executed on Databricks Serverless SDP

    @dp.table(
        name="bronze_orders_raw",
        comment="Raw ingested orders from Unity Catalog Volume via Auto Loader (append-only).",
        cluster_by=["_ingested_at"],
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
        return build_silver_orders_validated(spark.readStream.table("bronze_orders_raw"))  # noqa: F821

    @dp.table(
        name="silver_orders_quarantine",
        comment="Quarantined invalid order records with explicit _quarantine_reason (PII hashed/dropped).",
        cluster_by=["_ingested_at"],
    )
    def silver_orders_quarantine():
        return build_silver_orders_quarantine(spark.readStream.table("silver_orders_validated"))  # noqa: F821

    @dp.temporary_view(
        name="silver_orders_valid_stream",
        comment="Validated streaming records feeding Auto CDC deduplication into silver_orders_clean.",
    )
    def silver_orders_valid_stream():
        return build_silver_orders_valid_stream(spark.readStream.table("silver_orders_validated"))  # noqa: F821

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
        return build_gold_daily_orders_revenue(spark.read.table("silver_orders_clean"))  # noqa: F821

    @dp.materialized_view(
        name="gold_orders_daily",
        comment="Executive Gold table feeding Unity Catalog Metric View (orders_executive_metrics) with historical order-date FX rates.",
        cluster_by=["order_date", "country_code"],
    )
    def gold_orders_daily():
        target_catalog = spark.conf.get("target_catalog", "main")  # noqa: F821
        fx_daily = spark.read.table(f"{target_catalog}.reference_fx.bcb_ptax_daily_rates")  # noqa: F821
        return build_gold_orders_daily(spark.read.table("gold_daily_orders_revenue"), fx_daily_df=fx_daily)  # noqa: F821
