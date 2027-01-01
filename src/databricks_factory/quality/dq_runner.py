"""Data Quality & Contract Evidence Runner (L2 sample mode + L3 Databricks Spark tables mode)."""

from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import math
import re
import sys
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml

ISO_DATE_OR_TS_JAVA_REGEX = (
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}"
    r"([T ][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})?)?$"
)
ISO_DATE_OR_TS_PY_RE = re.compile(ISO_DATE_OR_TS_JAVA_REGEX)
EMAIL_JAVA_REGEX = r"(?i)[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
EMAIL_PY_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", re.IGNORECASE)


def _normalize_order_id_py(raw_id: Any) -> str:
    """Normaliza order_id e aplica a mesma máscara determinística de A6 caso contenha e-mail."""
    s = str(raw_id or "").strip()
    if not s:
        return ""
    if EMAIL_PY_RE.fullmatch(s):
        digest = hashlib.sha256(s.lower().encode("utf-8")).hexdigest()[:16]
        return f"email_sha256:{digest}"
    if EMAIL_PY_RE.search(s):
        digest = hashlib.sha256(s.lower().encode("utf-8")).hexdigest()[:16]
        return f"email_sha256:{digest}"
    return s


def _normalize_order_id_spark(col_expr: Any) -> Any:
    """Normaliza order_id no Spark alinhando IDs mascarados por e-mail (A6) entre Bronze e Quarentena."""
    from pyspark.sql import functions as F  # type: ignore

    trimmed = F.trim(F.coalesce(col_expr.cast("string"), F.lit("")))
    return F.when(
        trimmed.rlike(EMAIL_JAVA_REGEX),
        F.concat(F.lit("email_sha256:"), F.substring(F.sha2(F.lower(trimmed), 256), 1, 16)),
    ).otherwise(trimmed)

CURRENCY_TO_COUNTRY: dict[str, str] = {
    "BRL": "BR",
    "USD": "US",
    "MXN": "MX",
}

COUNTRY_TO_CURRENCY: dict[str, str] = {
    "BR": "BRL",
    "US": "USD",
    "MX": "MXN",
}
DEFAULT_MAX_FX_AGE_DAYS = 7
DEFAULT_MANDATORY_FX_HISTORY_DAYS = 730

SAMPLE_BRONZE_BATCH: list[dict[str, Any]] = [
    {
        "order_id": "ORD-1001",
        "customer_id": "CUST-01",
        "customer_email": "ana@empresa.com",
        "order_date": "2026-12-20",
        "updated_at": "2026-12-20T10:00:00Z",
        "currency": "brl",
        "status": "completed",
        "gross_amount": 250.0,
        "discount_amount": 25.0,
    },
    {
        "order_id": "ORD-1001",
        "customer_id": "CUST-01",
        "customer_email": "ana@empresa.com",
        "order_date": "2026-12-20",
        "updated_at": "2026-12-20T12:00:00Z",
        "currency": "BRL",
        "status": "COMPLETED",
        "gross_amount": 250.0,
        "discount_amount": 20.0,
    },
    {
        "order_id": "ORD-1002",
        "customer_id": "CUST-02",
        "customer_email": "bruno@empresa.com",
        "order_date": "2026-12-20",
        "updated_at": "2026-12-20T11:00:00Z",
        "currency": "BRL",
        "status": "COMPLETED",
        "gross_amount": 100.0,
        "discount_amount": 0.0,
    },
    {
        "order_id": "ORD-1003",
        "customer_id": "CUST-03",
        "customer_email": "carla@empresa.com",
        "order_date": "2026-12-20",
        "updated_at": "2026-12-20T11:30:00Z",
        "currency": "BRL",
        "status": "CANCELLED",
        "gross_amount": 80.0,
        "discount_amount": 0.0,
    },
]


def _parse_ts_utc(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    raw = str(value).strip()
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw)
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)
    except ValueError:
        return None


def _spark_df_loader(fqn: str) -> Any:
    """Retorna o Spark DataFrame de uma tabela Unity Catalog (sem coletar linhas brutas)."""
    from pyspark.sql import SparkSession  # type: ignore

    spark = SparkSession.builder.getOrCreate()
    return spark.table(fqn)


def _script_path() -> Path:
    raw_file = (
        globals().get("__file__")
        or inspect.getsourcefile(_script_path)
        or (sys.argv[0] if sys.argv else ".")
    )
    return Path(str(raw_file)).resolve()


def _resolve_contract_path(raw: str) -> Path:
    p = Path(raw)
    if p.exists():
        return p
    script = _script_path()
    for parent in script.parents:
        candidate = parent / raw
        if candidate.exists():
            return candidate
    return p


def evaluate_contract(contract_path: Path) -> dict[str, Any]:
    """Validação determinística local/CI sobre a amostra fixa SAMPLE_BRONZE_BATCH."""
    src_dir = str(_script_path().parents[2])
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    from databricks_factory.transformations.orders_medallion import (
        aggregate_silver_to_gold,
        transform_bronze_to_silver,
    )

    contract = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
    split = transform_bronze_to_silver(SAMPLE_BRONZE_BATCH)
    gold = aggregate_silver_to_gold(split.valid_records)

    total = len(SAMPLE_BRONZE_BATCH)
    quarantine_ratio = len(split.quarantined_records) / total if total else 0.0
    max_q = float(contract["quality_thresholds"]["max_quarantine_ratio"])

    silver_completed_net = round(
        sum(r["net_amount"] for r in split.valid_records if r["status"] == "COMPLETED"), 2
    )
    gold_net = round(sum(r["net_revenue"] for r in gold), 2)
    tolerance = float(contract["quality_thresholds"]["reconciliation_tolerance"])
    reconciled = abs(silver_completed_net - gold_net) <= tolerance

    pii_leaked = any("customer_email" in r for r in split.valid_records) or any(
        "customer_email" in r for r in gold
    )

    checks = {
        "quarantine_within_threshold": quarantine_ratio <= max_q,
        "silver_to_gold_reconciled": reconciled,
        "no_raw_pii_in_silver_or_gold": not pii_leaked,
        "gold_rows_non_empty": len(gold) > 0,
    }
    return {
        "dataset": contract["dataset"]["name"],
        "mode": "sample",
        "passed": all(checks.values()),
        "checks": checks,
        "metrics": {
            "bronze_input_rows": total,
            "silver_valid_rows": len(split.valid_records),
            "quarantined_rows": len(split.quarantined_records),
            "gold_rows": len(gold),
            "silver_completed_net": silver_completed_net,
            "gold_net": gold_net,
        },
    }


def _reconcile_buckets(
    left: dict[tuple[str, str], float],
    right: dict[tuple[str, str], float],
    tolerance: float,
) -> tuple[bool, list[dict[str, Any]]]:
    mismatches: list[dict[str, Any]] = []
    for key in sorted(set(left.keys()) | set(right.keys())):
        lv_raw = float(left.get(key, 0.0))
        rv_raw = float(right.get(key, 0.0))
        if not math.isfinite(lv_raw) or not math.isfinite(rv_raw):
            mismatches.append(
                {
                    "key": list(key),
                    "expected": str(lv_raw) if not math.isfinite(lv_raw) else round(lv_raw, 2),
                    "actual": str(rv_raw) if not math.isfinite(rv_raw) else round(rv_raw, 2),
                    "reason": "non_finite_value",
                }
            )
            continue
        lv = round(lv_raw, 2)
        rv = round(rv_raw, 2)
        if abs(lv - rv) > tolerance:
            mismatches.append({"key": list(key), "expected": lv, "actual": rv, "diff": round(abs(lv - rv), 4)})
    return len(mismatches) == 0, mismatches


def _count_non_finite_spark(df: Any, cols: tuple[str, ...]) -> int:
    from pyspark.sql import functions as F  # type: ignore

    present = [c for c in cols if c in df.columns]
    if not present:
        return 0
    exprs = [
        F.sum(
            F.when(
                F.col(c).cast("double").isNotNull()
                & (F.isnan(F.col(c).cast("double")) | (F.abs(F.col(c).cast("double")) == F.expr("double('Infinity')"))),
                F.lit(1),
            ).otherwise(F.lit(0))
        ).alias(f"nf_{c}")
        for c in present
    ]
    row = df.agg(*exprs).first()
    if row is None:
        return 0
    return sum(int(row[f"nf_{c}"] or 0) for c in present)


def _count_non_finite_rows(rows: list[dict[str, Any]], cols: tuple[str, ...]) -> int:
    cnt = 0
    for r in rows:
        for c in cols:
            if c in r and r[c] is not None:
                try:
                    val = float(r[c])
                except (TypeError, ValueError):
                    continue
                if not math.isfinite(val):
                    cnt += 1
    return cnt


def _extract_stats_from_spark_dfs(
    bronze_df: Any,
    silver_df: Any,
    gold_df: Any,
    gold_bi_df: Any,
    quarantine_df: Any,
    contract: dict[str, Any] | None = None,
    fx_df: Any | None = None,
    max_fx_age_days: int = DEFAULT_MAX_FX_AGE_DAYS,
    tolerance: float = 0.01,
    reference_date: date | None = None,
    mandatory_fx_history_days: int = DEFAULT_MANDATORY_FX_HISTORY_DAYS,
) -> dict[str, Any]:
    """Calcula todas as estatísticas de qualidade e contrato via agregações no Spark (zero coleta de linhas brutas)."""
    from pyspark.sql import Window  # type: ignore
    from pyspark.sql import functions as F  # type: ignore

    schema_cfg = (contract or {}).get("schema") or {}
    silver_cfg = schema_cfg.get("silver") or {}
    gold_cfg = schema_cfg.get("gold") or {}
    gold_bi_cfg = schema_cfg.get("gold_bi") or {}

    b_agg = bronze_df.agg(
        F.count("*").alias("cnt"),
        F.max("_ingested_at").alias("max_ingested_at"),
    ).first()
    bronze_count = int(b_agg["cnt"] or 0) if b_agg is not None else 0
    latest_ingested = _parse_ts_utc(b_agg["max_ingested_at"]) if b_agg is not None else None

    quarantine_count = int(quarantine_df.count())
    silver_count = int(silver_df.count())
    gold_count = int(gold_df.count())
    gold_bi_count = int(gold_bi_df.count())

    def _pk_dup_count(df: Any, pk_cols: list[str], total_cnt: int) -> int:
        if not pk_cols or total_cnt == 0:
            return 0
        if not all(c in df.columns for c in pk_cols):
            return total_cnt
        distinct_cnt = int(df.select(*pk_cols).distinct().count())
        return max(0, total_cnt - distinct_cnt)

    def _null_violations(df: Any, not_null_cols: list[str]) -> dict[str, int]:
        if not not_null_cols:
            return {}
        out: dict[str, int] = {}
        present = [c for c in not_null_cols if c in df.columns]
        missing = [c for c in not_null_cols if c not in df.columns]
        for mc in missing:
            out[mc] = int(df.count())
        if present:
            exprs = [
                F.sum(
                    F.when(
                        F.col(c).isNull() | (F.length(F.trim(F.col(c).cast("string"))) == 0),
                        F.lit(1),
                    ).otherwise(F.lit(0))
                ).alias(f"null_{c}")
                for c in present
            ]
            row = df.agg(*exprs).first()
            if row is not None:
                for c in present:
                    v = int(row[f"null_{c}"] or 0)
                    if v > 0:
                        out[c] = v
        return out

    silver_pk_dups = _pk_dup_count(silver_df, list(silver_cfg.get("primary_key") or ["order_id"]), silver_count)
    gold_pk_dups = _pk_dup_count(gold_df, list(gold_cfg.get("primary_key") or ["order_date", "currency"]), gold_count)
    gold_bi_pk_dups = _pk_dup_count(gold_bi_df, list(gold_bi_cfg.get("primary_key") or ["order_date", "country_code"]), gold_bi_count)

    not_null_violations: dict[str, dict[str, int]] = {}
    for layer_name, df_obj, cfg in (
        ("silver", silver_df, silver_cfg),
        ("gold", gold_df, gold_cfg),
        ("gold_bi", gold_bi_df, gold_bi_cfg),
    ):
        vmap = _null_violations(df_obj, list(cfg.get("not_null") or []))
        if vmap:
            not_null_violations[layer_name] = vmap

    allowed_statuses = [str(s).upper() for s in (silver_cfg.get("allowed_statuses") or ["COMPLETED", "REFUNDED", "CANCELLED"])]
    invalid_status_count = int(
        silver_df.filter(
            F.col("status").isNull() | (~F.upper(F.trim(F.col("status").cast("string"))).isin(allowed_statuses))
        ).count()
    ) if "status" in silver_df.columns else silver_count

    allowed_currencies = [str(c).upper() for c in (silver_cfg.get("allowed_currencies") or ["BRL", "USD", "MXN"])]
    invalid_currency_count = int(
        silver_df.filter(
            F.col("currency").isNull() | (~F.upper(F.trim(F.col("currency").cast("string"))).isin(allowed_currencies))
        ).count()
    ) if "currency" in silver_df.columns else silver_count

    min_net = float(silver_cfg.get("min_net_amount", 0.0))
    negative_net_count = int(
        silver_df.filter(F.col("net_amount").cast("double") < F.lit(min_net)).count()
    ) if "net_amount" in silver_df.columns else 0

    silver_agg_rows = (
        silver_df.filter(F.upper(F.col("status")) == "COMPLETED")
        .groupBy(F.col("order_date").cast("string").alias("order_date"), F.upper(F.col("currency")).alias("currency"))
        .agg(
            F.count("*").alias("order_count"),
            F.round(F.sum(F.col("gross_amount").cast("double")), 2).alias("gross_total"),
            F.round(F.sum(F.col("net_amount").cast("double")), 2).alias("net_total"),
        )
        .collect()
    )
    silver_buckets = {
        (str(r["order_date"])[:10], str(r["currency"])): {
            "order_count": int(r["order_count"] or 0),
            "gross_revenue": float(r["gross_total"] if r["gross_total"] is not None else 0.0),
            "net_revenue": float(r["net_total"] if r["net_total"] is not None else 0.0),
        }
        for r in silver_agg_rows
    }

    gold_agg_rows = (
        gold_df.groupBy(F.col("order_date").cast("string").alias("order_date"), F.upper(F.col("currency")).alias("currency"))
        .agg(
            F.sum(F.col("order_count").cast("long")).alias("order_count"),
            F.round(F.sum(F.col("gross_revenue").cast("double")), 2).alias("gross_total"),
            F.round(F.sum(F.col("net_revenue").cast("double")), 2).alias("net_total"),
        )
        .collect()
    )
    gold_buckets = {
        (str(r["order_date"])[:10], str(r["currency"])): {
            "order_count": int(r["order_count"] or 0),
            "gross_revenue": float(r["gross_total"] if r["gross_total"] is not None else 0.0),
            "net_revenue": float(r["net_total"] if r["net_total"] is not None else 0.0),
        }
        for r in gold_agg_rows
    }

    gold_bi_agg_rows = (
        gold_bi_df.groupBy(
            F.col("order_date").cast("string").alias("order_date"),
            F.upper(F.col("country_code")).alias("country_code"),
        )
        .agg(
            F.sum(F.col("completed_orders").cast("long")).alias("completed_orders"),
            F.round(F.sum(F.col("gross_revenue").cast("double")), 2).alias("gross_total"),
            F.round(F.sum(F.col("net_revenue").cast("double")), 2).alias("net_total"),
        )
        .collect()
    )
    gold_bi_buckets = {
        (str(r["order_date"])[:10], str(r["country_code"])): {
            "order_count": int(r["completed_orders"] or 0),
            "gross_revenue": float(r["gross_total"] if r["gross_total"] is not None else 0.0),
            "net_revenue": float(r["net_total"] if r["net_total"] is not None else 0.0),
        }
        for r in gold_bi_agg_rows
    }

    non_finite_count = (
        _count_non_finite_spark(silver_df, ("gross_amount", "discount_amount", "net_amount"))
        + _count_non_finite_spark(gold_df, ("gross_revenue", "net_revenue"))
        + _count_non_finite_spark(
            gold_bi_df, ("gross_revenue", "net_revenue", "fx_rate_to_brl", "gross_revenue_brl", "net_revenue_brl")
        )
    )

    # A2 + A6: Completude Bronze -> Silver ou Quarentena por order_id distinto (com alinhamento de e-mail mascarado)
    b_norm_id = _normalize_order_id_spark(F.col("order_id"))
    s_norm_id = _normalize_order_id_spark(F.col("order_id"))
    q_norm_id = _normalize_order_id_spark(F.col("order_id"))

    bronze_non_empty_ids = bronze_df.select(b_norm_id.alias("order_id")).filter(F.length("order_id") > 0).distinct()
    silver_non_empty_ids = silver_df.select(s_norm_id.alias("order_id")).filter(F.length("order_id") > 0).distinct()
    quarantine_non_empty_ids = quarantine_df.select(q_norm_id.alias("order_id")).filter(F.length("order_id") > 0).distinct()
    accounted_ids = silver_non_empty_ids.union(quarantine_non_empty_ids).distinct()
    missing_bronze_order_ids_count = int(
        bronze_non_empty_ids.join(accounted_ids, on="order_id", how="left_anti").count()
    )

    bronze_null_order_id_count = int(bronze_df.filter(F.length(b_norm_id) == 0).count())
    quarantine_null_order_id_count = int(quarantine_df.filter(F.length(q_norm_id) == 0).count())
    unaccounted_null_order_id_count = max(0, bronze_null_order_id_count - quarantine_null_order_id_count)

    # Rodada 5 — A2: Comparar cada order_id da Silver com a versão válida mais recente da Bronze
    # (updated_at, status, currency, order_date, gross_amount, discount_amount, net_amount),
    # de forma independente do código do pipeline SDP.
    bronze_silver_mismatch_count = 0
    required_bronze_biz = {"order_id", "order_date", "currency", "status", "gross_amount"}
    if required_bronze_biz.issubset(set(bronze_df.columns)):
        b_df = bronze_df
        for opt_c in ("customer_id", "updated_at", "discount_amount"):
            if opt_c not in b_df.columns:
                b_df = b_df.withColumn(opt_c, F.lit(None).cast("string"))

        b_raw_id = F.trim(F.coalesce(F.col("order_id").cast("string"), F.lit("")))
        b_raw_cust = F.trim(F.coalesce(F.col("customer_id").cast("string"), F.lit("")))
        b_raw_status = F.upper(F.trim(F.coalesce(F.col("status").cast("string"), F.lit(""))))
        b_raw_ccy = F.upper(F.trim(F.coalesce(F.col("currency").cast("string"), F.lit(""))))
        b_raw_od = F.trim(F.coalesce(F.col("order_date").cast("string"), F.lit("")))
        b_raw_upd = F.expr(
            "coalesce(nullif(trim(cast(updated_at AS STRING)), ''), trim(cast(order_date AS STRING)))"
        )
        b_gross_raw = F.expr("try_cast(gross_amount AS DOUBLE)")
        b_disc_raw = F.when(
            F.col("discount_amount").isNull() | (F.length(F.trim(F.col("discount_amount").cast("string"))) == 0),
            F.lit(0.0),
        ).otherwise(F.expr("try_cast(discount_amount AS DOUBLE)"))
        b_od_date = F.when(
            b_raw_od.rlike(ISO_DATE_OR_TS_JAVA_REGEX),
            F.expr("try_cast(substring(trim(cast(order_date AS STRING)), 1, 10) AS DATE)"),
        ).otherwise(F.lit(None).cast("date"))
        b_upd_ts = F.when(
            b_raw_upd.rlike(ISO_DATE_OR_TS_JAVA_REGEX),
            F.expr(
                "try_cast(coalesce(nullif(trim(cast(updated_at AS STRING)), ''), trim(cast(order_date AS STRING))) AS TIMESTAMP)"
            ),
        ).otherwise(F.lit(None).cast("timestamp"))

        b_gross = F.round(b_gross_raw, 2)
        b_disc = F.round(b_disc_raw, 2)
        b_net = F.round(b_gross - b_disc, 2)

        min_gross = float(silver_cfg.get("min_gross_amount", 0.0))
        min_disc = float(silver_cfg.get("min_discount_amount", 0.0))

        b_valid_cond = (
            (F.length(b_raw_id) > 0)
            & (~b_raw_id.rlike(EMAIL_JAVA_REGEX))
            & ((F.length(b_raw_cust) > 0) if "customer_id" in bronze_df.columns else F.lit(True))
            & b_raw_status.isin(allowed_statuses)
            & b_raw_ccy.isin(allowed_currencies)
            & b_gross_raw.isNotNull()
            & (~F.isnan(b_gross_raw))
            & (F.abs(b_gross_raw) != F.expr("double('Infinity')"))
            & b_disc_raw.isNotNull()
            & (~F.isnan(b_disc_raw))
            & (F.abs(b_disc_raw) != F.expr("double('Infinity')"))
            & (b_gross >= F.lit(min_gross))
            & (b_disc >= F.lit(min_disc))
            & (b_net >= F.lit(min_net))
            & b_od_date.isNotNull()
            & (b_od_date <= F.date_add(F.current_date(), 1))
            & b_upd_ts.isNotNull()
            & (b_upd_ts <= F.expr("current_timestamp() + INTERVAL 1 DAY"))
        )

        order_cols = [F.col("_b_updated_ts").desc()]
        if "_ingested_at" in b_df.columns:
            order_cols.append(F.col("_ingested_at").desc_nulls_last())
        w_latest_valid = Window.partitionBy("_b_order_id").orderBy(*order_cols)

        expected_silver = (
            b_df.filter(b_valid_cond)
            .select(
                b_raw_id.alias("_b_order_id"),
                b_od_date.alias("_b_order_date"),
                b_upd_ts.alias("_b_updated_ts"),
                b_raw_status.alias("_b_status"),
                b_raw_ccy.alias("_b_currency"),
                b_gross.alias("_b_gross"),
                b_disc.alias("_b_disc"),
                b_net.alias("_b_net"),
                *(
                    [F.col("_ingested_at")]
                    if "_ingested_at" in b_df.columns
                    else []
                ),
            )
            .withColumn("_rn", F.row_number().over(w_latest_valid))
            .filter(F.col("_rn") == 1)
            .drop("_rn")
        )

        s_proj = silver_df.select(
            F.trim(F.coalesce(F.col("order_id").cast("string"), F.lit(""))).alias("_s_order_id"),
            F.to_date(F.col("order_date")).alias("_s_order_date"),
            F.expr("try_cast(updated_at AS TIMESTAMP)").alias("_s_updated_ts"),
            F.upper(F.trim(F.coalesce(F.col("status").cast("string"), F.lit("")))).alias("_s_status"),
            F.upper(F.trim(F.coalesce(F.col("currency").cast("string"), F.lit("")))).alias("_s_currency"),
            F.round(F.col("gross_amount").cast("double"), 2).alias("_s_gross"),
            F.round(F.col("discount_amount").cast("double"), 2).alias("_s_disc"),
            F.round(F.col("net_amount").cast("double"), 2).alias("_s_net"),
        )

        compared = expected_silver.alias("e").join(
            s_proj.alias("s"),
            F.col("e._b_order_id") == F.col("s._s_order_id"),
            how="full_outer",
        )
        bs_bad = compared.filter(
            F.col("e._b_order_id").isNull()
            | F.col("s._s_order_id").isNull()
            | F.col("s._s_updated_ts").isNull()
            | (F.col("e._b_updated_ts") != F.col("s._s_updated_ts"))
            | (F.col("e._b_status") != F.col("s._s_status"))
            | (F.col("e._b_currency") != F.col("s._s_currency"))
            | F.col("s._s_order_date").isNull()
            | (F.col("e._b_order_date") != F.col("s._s_order_date"))
            | F.col("s._s_gross").isNull()
            | F.isnan(F.col("s._s_gross"))
            | (F.abs(F.col("e._b_gross") - F.col("s._s_gross")) > F.lit(tolerance))
            | F.col("s._s_disc").isNull()
            | F.isnan(F.col("s._s_disc"))
            | (F.abs(F.col("e._b_disc") - F.col("s._s_disc")) > F.lit(tolerance))
            | F.col("s._s_net").isNull()
            | F.isnan(F.col("s._s_net"))
            | (F.abs(F.col("e._b_net") - F.col("s._s_net")) > F.lit(tolerance))
        )
        bronze_silver_mismatch_count = int(bs_bad.count())

    # A1 + A4: Conferência de valores em reais (*_brl = valor nativo * fx_rate_to_brl) e taxas/datas contra bcb_ptax_daily_rates
    # Pedidos em moeda estrangeira anteriores à data inicial da série FX disponível (com BRL/FX nulos)
    # são reportados em contagem separada explícita (pre_fx_history_orders_count) sem travar o gate nem sumir em silêncio.
    required_brl_cols = ("fx_rate_date", "fx_rate_to_brl", "gross_revenue_brl", "net_revenue_brl")
    brl_mismatch_count = 0
    fx_rate_mismatch_count = 0
    pre_fx_history_orders_count = 0
    pre_fx_history_buckets_count = 0
    if gold_bi_count > 0:
        if not all(c in gold_bi_df.columns for c in required_brl_cols):
            brl_mismatch_count = gold_bi_count
            fx_rate_mismatch_count = gold_bi_count
        else:
            ccy_col = (
                F.upper(F.trim(F.col("currency_code").cast("string")))
                if "currency_code" in gold_bi_df.columns
                else F.when(F.upper(F.trim(F.col("country_code").cast("string"))) == "BR", F.lit("BRL"))
                .when(F.upper(F.trim(F.col("country_code").cast("string"))) == "US", F.lit("USD"))
                .when(F.upper(F.trim(F.col("country_code").cast("string"))) == "MX", F.lit("MXN"))
                .otherwise(F.upper(F.trim(F.col("country_code").cast("string"))))
            )
            bi_norm = gold_bi_df.select(
                F.to_date(F.col("order_date")).alias("_od"),
                ccy_col.alias("_ccy"),
                F.col("completed_orders").cast("long").alias("_orders"),
                F.col("gross_revenue").cast("double").alias("_gross"),
                F.col("net_revenue").cast("double").alias("_net"),
                F.to_date(F.col("fx_rate_date")).alias("_fx_date"),
                F.col("fx_rate_to_brl").cast("double").alias("_fx_rate"),
                F.col("gross_revenue_brl").cast("double").alias("_gross_brl"),
                F.col("net_revenue_brl").cast("double").alias("_net_brl"),
            )

            fx_clean = None
            if fx_df is not None:
                fx_clean = (
                    fx_df.select(
                        F.to_date(F.col("rate_date")).alias("_ref_date"),
                        F.upper(F.trim(F.col("currency_code").cast("string"))).alias("_ref_ccy"),
                        F.col("rate_to_brl").cast("double").alias("_ref_rate"),
                    )
                    .filter(
                        F.col("_ref_date").isNotNull()
                        & F.col("_ref_rate").isNotNull()
                        & (~F.isnan(F.col("_ref_rate")))
                        & (F.col("_ref_rate") > F.lit(0.0))
                    )
                )
                earliest_fx = fx_clean.groupBy("_ref_ccy").agg(F.min("_ref_date").alias("_earliest_fx_date"))
                bi_with_bounds = bi_norm.join(earliest_fx, bi_norm["_ccy"] == earliest_fx["_ref_ccy"], how="left").drop("_ref_ccy")
            else:
                bi_with_bounds = bi_norm.withColumn("_earliest_fx_date", F.lit(None).cast("date"))

            mandatory_cutoff = (reference_date or datetime.now(UTC).date()) - timedelta(days=mandatory_fx_history_days)
            is_pre_fx_expr = (
                (F.col("_ccy") != "BRL")
                & (F.col("_od") < F.lit(mandatory_cutoff))
                & (F.col("_earliest_fx_date").isNull() | (F.col("_od") < F.col("_earliest_fx_date")))
                & F.col("_fx_date").isNull()
                & F.col("_fx_rate").isNull()
                & F.col("_gross_brl").isNull()
                & F.col("_net_brl").isNull()
            )

            pre_fx_agg = (
                bi_with_bounds.filter(is_pre_fx_expr)
                .agg(
                    F.count("*").alias("buckets"),
                    F.coalesce(F.sum("_orders"), F.lit(0)).alias("orders"),
                )
                .first()
            )
            if pre_fx_agg is not None:
                pre_fx_history_buckets_count = int(pre_fx_agg["buckets"] or 0)
                pre_fx_history_orders_count = int(pre_fx_agg["orders"] or 0)

            bi_active = bi_with_bounds.filter(~is_pre_fx_expr)

            brl_bad = bi_active.filter(
                F.col("_fx_rate").isNull()
                | F.isnan(F.col("_fx_rate"))
                | (F.col("_fx_rate") <= F.lit(0.0))
                | F.col("_gross_brl").isNull()
                | F.isnan(F.col("_gross_brl"))
                | F.col("_net_brl").isNull()
                | F.isnan(F.col("_net_brl"))
                | (F.abs(F.round(F.col("_gross") * F.col("_fx_rate"), 2) - F.round(F.col("_gross_brl"), 2)) > F.lit(tolerance))
                | (F.abs(F.round(F.col("_net") * F.col("_fx_rate"), 2) - F.round(F.col("_net_brl"), 2)) > F.lit(tolerance))
            )
            brl_mismatch_count = int(brl_bad.count())

            brl_native_bad = bi_active.filter(
                (F.col("_ccy") == "BRL")
                & (
                    F.col("_fx_date").isNull()
                    | F.col("_fx_rate").isNull()
                    | F.isnan(F.col("_fx_rate"))
                    | (F.abs(F.col("_fx_rate") - F.lit(1.0)) > F.lit(1e-6))
                )
            )
            fx_rate_mismatch_count += int(brl_native_bad.count())

            foreign_bi = bi_active.filter(F.col("_ccy") != "BRL")
            foreign_count = int(foreign_bi.count())
            if foreign_count > 0:
                if fx_clean is None:
                    fx_rate_mismatch_count += foreign_count
                else:
                    joined_fx = foreign_bi.alias("b").join(
                        fx_clean.alias("r"),
                        (F.col("b._ccy") == F.col("r._ref_ccy"))
                        & (F.col("r._ref_date") <= F.col("b._od"))
                        & (F.datediff(F.col("b._od"), F.col("r._ref_date")) <= F.lit(max_fx_age_days)),
                        how="left",
                    )
                    w_fx = Window.partitionBy("b._od", "b._ccy").orderBy(F.col("r._ref_date").desc_nulls_last())
                    best_fx = joined_fx.withColumn("_rn", F.row_number().over(w_fx)).filter(F.col("_rn") == 1)
                    foreign_bad = best_fx.filter(
                        F.col("b._fx_date").isNull()
                        | F.col("b._fx_rate").isNull()
                        | F.isnan(F.col("b._fx_rate"))
                        | F.col("r._ref_date").isNull()
                        | F.col("r._ref_rate").isNull()
                        | (F.col("b._fx_date") != F.col("r._ref_date"))
                        | (F.abs(F.col("b._fx_rate") - F.col("r._ref_rate")) > F.lit(1e-6))
                        | (F.datediff(F.col("b._od"), F.col("b._fx_date")) < F.lit(0))
                        | (F.datediff(F.col("b._od"), F.col("b._fx_date")) > F.lit(max_fx_age_days))
                    )
                    fx_rate_mismatch_count += int(foreign_bad.count())

    return {
        "bronze_count": bronze_count,
        "latest_ingested": latest_ingested,
        "quarantine_count": quarantine_count,
        "silver_count": silver_count,
        "gold_count": gold_count,
        "gold_bi_count": gold_bi_count,
        "silver_buckets": silver_buckets,
        "gold_buckets": gold_buckets,
        "gold_bi_buckets": gold_bi_buckets,
        "non_finite_count": non_finite_count,
        "missing_bronze_order_ids_count": missing_bronze_order_ids_count,
        "bronze_null_order_id_count": bronze_null_order_id_count,
        "unaccounted_null_order_id_count": unaccounted_null_order_id_count,
        "bronze_silver_mismatch_count": bronze_silver_mismatch_count,
        "brl_mismatch_count": brl_mismatch_count,
        "fx_rate_mismatch_count": fx_rate_mismatch_count,
        "pre_fx_history_orders_count": pre_fx_history_orders_count,
        "pre_fx_history_buckets_count": pre_fx_history_buckets_count,
        "contract_violations": {
            "silver_pk_duplicates": silver_pk_dups,
            "gold_pk_duplicates": gold_pk_dups,
            "gold_bi_pk_duplicates": gold_bi_pk_dups,
            "not_null_violations": not_null_violations,
            "invalid_status_count": invalid_status_count,
            "invalid_currency_count": invalid_currency_count,
            "negative_net_count": negative_net_count,
        },
        "layer_columns": {
            "silver": set(silver_df.columns),
            "quarantine": set(quarantine_df.columns),
            "gold": set(gold_df.columns),
            "gold_bi": set(gold_bi_df.columns),
        },
        "columns_union": set(silver_df.columns) | set(quarantine_df.columns) | set(gold_df.columns) | set(gold_bi_df.columns),
    }


def _extract_stats_from_dict_tables(
    bronze_tbl: dict[str, Any],
    silver_tbl: dict[str, Any],
    gold_tbl: dict[str, Any],
    gold_bi_tbl: dict[str, Any],
    quarantine_tbl: dict[str, Any],
    contract: dict[str, Any] | None = None,
    fx_tbl: dict[str, Any] | None = None,
    max_fx_age_days: int = DEFAULT_MAX_FX_AGE_DAYS,
    tolerance: float = 0.01,
    reference_date: date | None = None,
    mandatory_fx_history_days: int = DEFAULT_MANDATORY_FX_HISTORY_DAYS,
) -> dict[str, Any]:
    schema_cfg = (contract or {}).get("schema") or {}
    silver_cfg = schema_cfg.get("silver") or {}
    gold_cfg = schema_cfg.get("gold") or {}
    gold_bi_cfg = schema_cfg.get("gold_bi") or {}

    bronze_rows = bronze_tbl.get("rows") or []
    silver_rows = silver_tbl.get("rows") or []
    gold_rows = gold_tbl.get("rows") or []
    gold_bi_rows = gold_bi_tbl.get("rows") or []
    quarantine_rows = quarantine_tbl.get("rows") or []

    ingested_ts = [ts for ts in (_parse_ts_utc(r.get("_ingested_at")) for r in bronze_rows) if ts is not None]
    latest_ingested = max(ingested_ts) if ingested_ts else None

    def _pk_dup_rows(rows: list[dict[str, Any]], pk_cols: list[str]) -> int:
        if not pk_cols or not rows:
            return 0
        seen = {tuple(r.get(c) for c in pk_cols) for r in rows}
        return max(0, len(rows) - len(seen))

    def _null_viol_rows(rows: list[dict[str, Any]], not_null_cols: list[str]) -> dict[str, int]:
        out: dict[str, int] = {}
        for c in not_null_cols:
            cnt = sum(1 for r in rows if r.get(c) is None or not str(r.get(c)).strip())
            if cnt > 0:
                out[c] = cnt
        return out

    silver_pk_dups = _pk_dup_rows(silver_rows, list(silver_cfg.get("primary_key") or ["order_id"]))
    gold_pk_dups = _pk_dup_rows(gold_rows, list(gold_cfg.get("primary_key") or ["order_date", "currency"]))
    gold_bi_pk_dups = _pk_dup_rows(gold_bi_rows, list(gold_bi_cfg.get("primary_key") or ["order_date", "country_code"]))

    not_null_violations: dict[str, dict[str, int]] = {}
    for layer_name, rows_obj, cfg in (
        ("silver", silver_rows, silver_cfg),
        ("gold", gold_rows, gold_cfg),
        ("gold_bi", gold_bi_rows, gold_bi_cfg),
    ):
        vmap = _null_viol_rows(rows_obj, list(cfg.get("not_null") or []))
        if vmap:
            not_null_violations[layer_name] = vmap

    allowed_statuses = {str(s).upper() for s in (silver_cfg.get("allowed_statuses") or ["COMPLETED", "REFUNDED", "CANCELLED"])}
    invalid_status_count = sum(1 for r in silver_rows if str(r.get("status") or "").strip().upper() not in allowed_statuses)

    allowed_currencies = {str(c).upper() for c in (silver_cfg.get("allowed_currencies") or ["BRL", "USD", "MXN"])}
    invalid_currency_count = sum(1 for r in silver_rows if str(r.get("currency") or "").strip().upper() not in allowed_currencies)

    min_net = float(silver_cfg.get("min_net_amount", 0.0))
    negative_net_count = sum(
        1 for r in silver_rows if r.get("net_amount") is not None and float(r["net_amount"]) < min_net
    )

    silver_buckets: dict[tuple[str, str], dict[str, float]] = defaultdict(
        lambda: {"order_count": 0.0, "gross_revenue": 0.0, "net_revenue": 0.0}
    )
    for r in silver_rows:
        if str(r.get("status") or "").upper() == "COMPLETED":
            key = (str(r.get("order_date") or "")[:10], str(r.get("currency") or "").upper())
            b = silver_buckets[key]
            b["order_count"] += 1
            b["gross_revenue"] += float(r.get("gross_amount") or 0.0)
            b["net_revenue"] += float(r.get("net_amount") or 0.0)

    gold_buckets: dict[tuple[str, str], dict[str, float]] = defaultdict(
        lambda: {"order_count": 0.0, "gross_revenue": 0.0, "net_revenue": 0.0}
    )
    for r in gold_rows:
        key = (str(r.get("order_date") or "")[:10], str(r.get("currency") or "").upper())
        b = gold_buckets[key]
        b["order_count"] += float(r.get("order_count") or 0)
        b["gross_revenue"] += float(r.get("gross_revenue") or 0.0)
        b["net_revenue"] += float(r.get("net_revenue") or 0.0)

    gold_bi_buckets: dict[tuple[str, str], dict[str, float]] = defaultdict(
        lambda: {"order_count": 0.0, "gross_revenue": 0.0, "net_revenue": 0.0}
    )
    for r in gold_bi_rows:
        key = (str(r.get("order_date") or "")[:10], str(r.get("country_code") or "").upper())
        b = gold_bi_buckets[key]
        b["order_count"] += float(r.get("completed_orders") or 0)
        b["gross_revenue"] += float(r.get("gross_revenue") or 0.0)
        b["net_revenue"] += float(r.get("net_revenue") or 0.0)

    def _tbl_cols(tbl: dict[str, Any], rows: list[dict[str, Any]]) -> set[str]:
        out = set(tbl.get("columns") or [])
        for r in rows:
            out.update(r.keys())
        return out

    layer_columns = {
        "silver": _tbl_cols(silver_tbl, silver_rows),
        "quarantine": _tbl_cols(quarantine_tbl, quarantine_rows),
        "gold": _tbl_cols(gold_tbl, gold_rows),
        "gold_bi": _tbl_cols(gold_bi_tbl, gold_bi_rows),
    }
    cols = set().union(*layer_columns.values())

    non_finite_count = (
        _count_non_finite_rows(silver_rows, ("gross_amount", "discount_amount", "net_amount"))
        + _count_non_finite_rows(gold_rows, ("gross_revenue", "net_revenue"))
        + _count_non_finite_rows(
            gold_bi_rows, ("gross_revenue", "net_revenue", "fx_rate_to_brl", "gross_revenue_brl", "net_revenue_brl")
        )
    )

    # A2 + A6: Completude Bronze -> Silver ou Quarentena (dict mode, com alinhamento de e-mail mascarado)
    bronze_non_empty_ids = {_normalize_order_id_py(r.get("order_id")) for r in bronze_rows if _normalize_order_id_py(r.get("order_id"))}
    accounted_ids = {_normalize_order_id_py(r.get("order_id")) for r in silver_rows if _normalize_order_id_py(r.get("order_id"))} | {
        _normalize_order_id_py(r.get("order_id")) for r in quarantine_rows if _normalize_order_id_py(r.get("order_id"))
    }
    missing_bronze_order_ids_count = len(bronze_non_empty_ids - accounted_ids)
    bronze_null_order_id_count = sum(1 for r in bronze_rows if not str(r.get("order_id") or "").strip())
    quarantine_null_order_id_count = sum(1 for r in quarantine_rows if not str(r.get("order_id") or "").strip())
    unaccounted_null_order_id_count = max(0, bronze_null_order_id_count - quarantine_null_order_id_count)

    # Rodada 5 — A2 (dict mode): comparar versão válida mais recente da Bronze vs Silver
    bronze_silver_mismatch_count = 0
    if bronze_rows and {"order_id", "order_date", "currency", "status", "gross_amount"}.issubset(
        set(bronze_rows[0].keys())
    ):
        now_lim_ts = datetime.now(UTC) + timedelta(days=1)
        now_lim_date = now_lim_ts.date()
        min_gross = float(silver_cfg.get("min_gross_amount", 0.0))
        min_disc = float(silver_cfg.get("min_discount_amount", 0.0))
        expected_map: dict[str, tuple[datetime, dict[str, Any]]] = {}
        for r in bronze_rows:
            oid = str(r.get("order_id") or "").strip()
            if not oid or EMAIL_PY_RE.search(oid):
                continue
            if "customer_id" in r and not str(r.get("customer_id") or "").strip():
                continue
            st = str(r.get("status") or "").strip().upper()
            ccy = str(r.get("currency") or "").strip().upper()
            if st not in allowed_statuses or ccy not in allowed_currencies:
                continue
            try:
                g = float(r["gross_amount"])
                d = float(0.0 if r.get("discount_amount") in (None, "") else r["discount_amount"])
            except (TypeError, ValueError, KeyError):
                continue
            if not (math.isfinite(g) and math.isfinite(d)):
                continue
            g, d = round(g, 2), round(d, 2)
            n = round(g - d, 2)
            if g < min_gross or d < min_disc or n < min_net:
                continue
            od_raw = str(r.get("order_date") or "").strip()
            if not ISO_DATE_OR_TS_PY_RE.fullmatch(od_raw):
                continue
            try:
                od = date.fromisoformat(od_raw[:10])
            except ValueError:
                continue
            if od > now_lim_date:
                continue
            upd_raw = str(r.get("updated_at") or od_raw).strip()
            if not ISO_DATE_OR_TS_PY_RE.fullmatch(upd_raw):
                continue
            upd_ts = _parse_ts_utc(upd_raw)
            if upd_ts is None or upd_ts > now_lim_ts:
                continue
            prev = expected_map.get(oid)
            if prev is None or upd_ts >= prev[0]:
                expected_map[oid] = (
                    upd_ts,
                    {
                        "order_date": od.isoformat(),
                        "updated_at": upd_ts,
                        "status": st,
                        "currency": ccy,
                        "gross_amount": g,
                        "discount_amount": d,
                        "net_amount": n,
                    },
                )
        silver_by_id = {str(r.get("order_id") or "").strip(): r for r in silver_rows}
        for oid in set(expected_map.keys()) | set(silver_by_id.keys()):
            exp_entry = expected_map.get(oid)
            sr = silver_by_id.get(oid)
            if exp_entry is None or sr is None:
                bronze_silver_mismatch_count += 1
                continue
            exp = exp_entry[1]
            s_upd = _parse_ts_utc(sr.get("updated_at"))
            try:
                sg = round(float(sr.get("gross_amount")), 2)
                sd = round(float(sr.get("discount_amount", 0.0)), 2)
                sn = round(float(sr.get("net_amount")), 2)
            except (TypeError, ValueError):
                bronze_silver_mismatch_count += 1
                continue
            if (
                s_upd != exp["updated_at"]
                or str(sr.get("status") or "").strip().upper() != exp["status"]
                or str(sr.get("currency") or "").strip().upper() != exp["currency"]
                or str(sr.get("order_date") or "")[:10] != exp["order_date"]
                or abs(sg - exp["gross_amount"]) > tolerance
                or abs(sd - exp["discount_amount"]) > tolerance
                or abs(sn - exp["net_amount"]) > tolerance
            ):
                bronze_silver_mismatch_count += 1

    # A1: Conferência BRL + taxas/datas contra bcb_ptax_daily_rates (dict mode)
    from datetime import date as _date

    fx_rows = (fx_tbl or {}).get("rows") or []
    fx_index: dict[str, list[tuple[_date, float]]] = defaultdict(list)
    for fr in fx_rows:
        rd_raw = str(fr.get("rate_date") or "")[:10]
        ccy_raw = str(fr.get("currency_code") or "").strip().upper()
        try:
            rd = _date.fromisoformat(rd_raw)
            rt = float(fr.get("rate_to_brl"))
        except (TypeError, ValueError):
            continue
        if ccy_raw and math.isfinite(rt) and rt > 0:
            fx_index[ccy_raw].append((rd, rt))
    for rates_list in fx_index.values():
        rates_list.sort(key=lambda item: item[0], reverse=True)

    brl_mismatch_count = 0
    fx_rate_mismatch_count = 0
    pre_fx_history_orders_count = 0
    pre_fx_history_buckets_count = 0
    mandatory_cutoff = (reference_date or datetime.now(UTC).date()) - timedelta(days=mandatory_fx_history_days)
    earliest_fx_by_ccy = {ccy: min(d for d, _ in rlist) for ccy, rlist in fx_index.items() if rlist}
    for br in gold_bi_rows:
        od_raw = str(br.get("order_date") or "")[:10]
        ccy = str(br.get("currency_code") or "").strip().upper() or COUNTRY_TO_CURRENCY.get(
            str(br.get("country_code") or "").strip().upper(), str(br.get("country_code") or "").strip().upper()
        )
        fx_date_raw = str(br.get("fx_rate_date") or "")[:10] if br.get("fx_rate_date") is not None else ""
        try:
            fx_rate = float(br["fx_rate_to_brl"]) if br.get("fx_rate_to_brl") is not None else None
            gross_v = float(br.get("gross_revenue") or 0.0)
            net_v = float(br.get("net_revenue") or 0.0)
            gross_brl = float(br["gross_revenue_brl"]) if br.get("gross_revenue_brl") is not None else None
            net_brl = float(br["net_revenue_brl"]) if br.get("net_revenue_brl") is not None else None
        except (TypeError, ValueError):
            brl_mismatch_count += 1
            fx_rate_mismatch_count += 1
            continue

        if ccy != "BRL":
            try:
                od_parsed = _date.fromisoformat(od_raw)
            except ValueError:
                od_parsed = None
            earliest_ccy = earliest_fx_by_ccy.get(ccy)
            if (
                od_parsed is not None
                and od_parsed < mandatory_cutoff
                and (earliest_ccy is None or od_parsed < earliest_ccy)
                and not fx_date_raw
                and fx_rate is None
                and gross_brl is None
                and net_brl is None
            ):
                pre_fx_history_buckets_count += 1
                pre_fx_history_orders_count += int(br.get("completed_orders") or 0)
                continue

        if (
            fx_rate is None
            or not math.isfinite(fx_rate)
            or fx_rate <= 0
            or gross_brl is None
            or not math.isfinite(gross_brl)
            or net_brl is None
            or not math.isfinite(net_brl)
            or abs(round(gross_v * fx_rate, 2) - round(gross_brl, 2)) > tolerance
            or abs(round(net_v * fx_rate, 2) - round(net_brl, 2)) > tolerance
        ):
            brl_mismatch_count += 1

        if ccy == "BRL":
            if not fx_date_raw or fx_rate is None or abs(fx_rate - 1.0) > 1e-6:
                fx_rate_mismatch_count += 1
        else:
            try:
                od = _date.fromisoformat(od_raw)
                fxd = _date.fromisoformat(fx_date_raw) if fx_date_raw else None
            except ValueError:
                fx_rate_mismatch_count += 1
                continue
            expected_pair = next(
                ((d, r) for d, r in fx_index.get(ccy, []) if d <= od and (od - d).days <= max_fx_age_days),
                None,
            )
            if (
                fxd is None
                or fx_rate is None
                or expected_pair is None
                or fxd != expected_pair[0]
                or abs(fx_rate - expected_pair[1]) > 1e-6
                or (od - fxd).days < 0
                or (od - fxd).days > max_fx_age_days
            ):
                fx_rate_mismatch_count += 1

    return {
        "bronze_count": len(bronze_rows),
        "latest_ingested": latest_ingested,
        "quarantine_count": len(quarantine_rows),
        "silver_count": len(silver_rows),
        "gold_count": len(gold_rows),
        "gold_bi_count": len(gold_bi_rows),
        "silver_buckets": dict(silver_buckets),
        "gold_buckets": dict(gold_buckets),
        "gold_bi_buckets": dict(gold_bi_buckets),
        "non_finite_count": non_finite_count,
        "missing_bronze_order_ids_count": missing_bronze_order_ids_count,
        "bronze_null_order_id_count": bronze_null_order_id_count,
        "unaccounted_null_order_id_count": unaccounted_null_order_id_count,
        "bronze_silver_mismatch_count": bronze_silver_mismatch_count,
        "brl_mismatch_count": brl_mismatch_count,
        "fx_rate_mismatch_count": fx_rate_mismatch_count,
        "pre_fx_history_orders_count": pre_fx_history_orders_count,
        "pre_fx_history_buckets_count": pre_fx_history_buckets_count,
        "contract_violations": {
            "silver_pk_duplicates": silver_pk_dups,
            "gold_pk_duplicates": gold_pk_dups,
            "gold_bi_pk_duplicates": gold_bi_pk_dups,
            "not_null_violations": not_null_violations,
            "invalid_status_count": invalid_status_count,
            "invalid_currency_count": invalid_currency_count,
            "negative_net_count": negative_net_count,
        },
        "layer_columns": layer_columns,
        "columns_union": cols,
    }


def _reconcile_measure_buckets(
    left: dict[tuple[str, str], dict[str, float]],
    right: dict[tuple[str, str], dict[str, float]],
    tolerance: float,
) -> tuple[bool, list[dict[str, Any]]]:
    """Concilia simultaneamente order_count, gross_revenue e net_revenue por bucket."""
    all_mismatches: list[dict[str, Any]] = []
    for metric, tol in (("order_count", 0.0), ("gross_revenue", tolerance), ("net_revenue", tolerance)):
        l_map = {k: float(v.get(metric, 0.0)) for k, v in left.items()}
        r_map = {k: float(v.get(metric, 0.0)) for k, v in right.items()}
        ok, mm = _reconcile_buckets(l_map, r_map, tol)
        if not ok:
            for item in mm:
                all_mismatches.append({"metric": metric, **item})
    return len(all_mismatches) == 0, all_mismatches


def evaluate_tables_contract(
    contract_path: Path,
    catalog: str,
    schema: str,
    table_loader: Callable[[str], dict[str, Any]] | None = None,
    df_loader: Callable[[str], Any] | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Valida Bronze, Silver, Gold (`gold_daily_orders_revenue`), Gold BI (`gold_orders_daily`) e Quarentena via agregações Spark."""
    if not catalog or not schema:
        raise ValueError("Modo 'tables' exige --catalog e --schema preenchidos.")

    contract = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
    layers = contract["dataset"]["medallion_layers"]
    bronze_fqn = f"{catalog}.{schema}.{layers['bronze']}"
    silver_fqn = f"{catalog}.{schema}.{layers['silver']}"
    gold_fqn = f"{catalog}.{schema}.{layers['gold']}"
    gold_bi_fqn = f"{catalog}.{schema}.{layers.get('gold_bi', 'gold_orders_daily')}"
    quarantine_fqn = f"{catalog}.{schema}.{layers.get('quarantine', 'silver_orders_quarantine')}"
    fx_fqn = f"{catalog}.reference_fx.bcb_ptax_daily_rates"
    tolerance = float(contract["quality_thresholds"]["reconciliation_tolerance"])
    max_fx_age_days = int(contract.get("quality_thresholds", {}).get("max_fx_age_days", DEFAULT_MAX_FX_AGE_DAYS))
    mandatory_fx_history_days = int(
        contract.get("quality_thresholds", {}).get("mandatory_fx_history_days", DEFAULT_MANDATORY_FX_HISTORY_DAYS)
    )
    ref_date = (now_utc or datetime.now(UTC)).date()

    if table_loader is not None:
        try:
            fx_tbl = table_loader(fx_fqn)
        except (KeyError, AssertionError):
            fx_tbl = None
        stats = _extract_stats_from_dict_tables(
            table_loader(bronze_fqn),
            table_loader(silver_fqn),
            table_loader(gold_fqn),
            table_loader(gold_bi_fqn),
            table_loader(quarantine_fqn),
            contract=contract,
            fx_tbl=fx_tbl,
            max_fx_age_days=max_fx_age_days,
            tolerance=tolerance,
            reference_date=ref_date,
            mandatory_fx_history_days=mandatory_fx_history_days,
        )
    else:
        spark_loader = df_loader or _spark_df_loader
        try:
            fx_df = spark_loader(fx_fqn)
        except (KeyError, AssertionError):
            fx_df = None
        stats = _extract_stats_from_spark_dfs(
            spark_loader(bronze_fqn),
            spark_loader(silver_fqn),
            spark_loader(gold_fqn),
            spark_loader(gold_bi_fqn),
            spark_loader(quarantine_fqn),
            contract=contract,
            fx_df=fx_df,
            max_fx_age_days=max_fx_age_days,
            tolerance=tolerance,
            reference_date=ref_date,
            mandatory_fx_history_days=mandatory_fx_history_days,
        )

    bronze_count = stats["bronze_count"]
    quarantine_count = stats["quarantine_count"]
    quarantine_ratio = (quarantine_count / bronze_count) if bronze_count > 0 else (1.0 if quarantine_count > 0 else 0.0)
    max_q = float(contract["quality_thresholds"]["max_quarantine_ratio"])

    # Conciliação completa das 3 medidas (order_count, gross_revenue, net_revenue) por (order_date, currency)
    silver_gold_ok, silver_gold_mismatches = _reconcile_measure_buckets(
        stats["silver_buckets"], stats["gold_buckets"], tolerance
    )

    # Conciliação completa das 3 medidas por (order_date, country_code): gold_daily_orders_revenue <-> gold_orders_daily (BI)
    expected_bi_buckets: dict[tuple[str, str], dict[str, float]] = defaultdict(
        lambda: {"order_count": 0.0, "gross_revenue": 0.0, "net_revenue": 0.0}
    )
    for (order_date, currency), m_vals in stats["gold_buckets"].items():
        cc = CURRENCY_TO_COUNTRY.get(currency, currency)
        eb = expected_bi_buckets[(order_date, cc)]
        eb["order_count"] += float(m_vals.get("order_count", 0.0))
        eb["gross_revenue"] += float(m_vals.get("gross_revenue", 0.0))
        eb["net_revenue"] += float(m_vals.get("net_revenue", 0.0))
    gold_bi_ok, gold_bi_mismatches = _reconcile_measure_buckets(
        dict(expected_bi_buckets), stats["gold_bi_buckets"], tolerance
    )

    pii_cols_lower = {c.lower() for c in (contract.get("governance", {}).get("pii_columns") or ["customer_email"])}
    schema_cfg = contract.get("schema") or {}
    unexpected_columns: dict[str, list[str]] = {}
    layer_cols = stats.get("layer_columns") or {}
    for layer_name in ("silver", "quarantine", "gold", "gold_bi"):
        present = layer_cols.get(layer_name, set())
        allowed = set((schema_cfg.get(layer_name) or {}).get("allowed_columns") or [])
        bad_cols = sorted(
            c for c in present if c.lower() in pii_cols_lower or (allowed and c not in allowed)
        )
        if bad_cols:
            unexpected_columns[layer_name] = bad_cols

    pii_leaked = bool(unexpected_columns) or any(c.lower() in pii_cols_lower for c in stats["columns_union"])

    # Freshness medida EXCLUSIVAMENTE por _ingested_at da Bronze; rejeita idade negativa (data futura) ou > SLA
    freshness_sla_hours = float(contract.get("sla", {}).get("freshness_hours", 24))
    ref_now = now_utc or datetime.now(UTC)
    latest_ts = stats["latest_ingested"]
    freshness_age_hours = round((ref_now - latest_ts).total_seconds() / 3600.0, 4) if latest_ts else None
    freshness_ok = (
        freshness_age_hours is not None
        and 0.0 <= freshness_age_hours <= freshness_sla_hours
    )

    silver_completed_net_raw = sum(float(b["net_revenue"]) for b in stats["silver_buckets"].values())
    gold_net_raw = sum(float(b["net_revenue"]) for b in stats["gold_buckets"].values())
    gold_bi_net_raw = sum(float(b["net_revenue"]) for b in stats["gold_bi_buckets"].values())
    silver_completed_net = round(silver_completed_net_raw, 2) if math.isfinite(silver_completed_net_raw) else None
    gold_net = round(gold_net_raw, 2) if math.isfinite(gold_net_raw) else None
    gold_bi_net = round(gold_bi_net_raw, 2) if math.isfinite(gold_bi_net_raw) else None

    non_finite_count = int(stats.get("non_finite_count", 0))
    no_non_finite = (
        non_finite_count == 0
        and silver_completed_net is not None
        and gold_net is not None
        and gold_bi_net is not None
    )

    cv = stats.get("contract_violations") or {}
    missing_bronze_order_ids_count = int(stats.get("missing_bronze_order_ids_count", 0))
    unaccounted_null_order_id_count = int(stats.get("unaccounted_null_order_id_count", 0))
    bronze_silver_mismatch_count = int(stats.get("bronze_silver_mismatch_count", 0))
    brl_mismatch_count = int(stats.get("brl_mismatch_count", 0))
    fx_rate_mismatch_count = int(stats.get("fx_rate_mismatch_count", 0))

    checks = {
        "quarantine_within_threshold": quarantine_ratio <= max_q,
        "bronze_orders_accounted": missing_bronze_order_ids_count == 0 and unaccounted_null_order_id_count == 0,
        "bronze_silver_latest_values_reconciled": bronze_silver_mismatch_count == 0,
        "silver_to_gold_reconciled": silver_gold_ok,
        "gold_bi_reconciled": gold_bi_ok,
        "gold_bi_brl_reconciled": brl_mismatch_count == 0,
        "gold_bi_fx_rates_verified": fx_rate_mismatch_count == 0,
        "silver_primary_key_unique": int(cv.get("silver_pk_duplicates", 0)) == 0,
        "gold_primary_key_unique": (
            int(cv.get("gold_pk_duplicates", 0)) == 0 and int(cv.get("gold_bi_pk_duplicates", 0)) == 0
        ),
        "contract_not_null_enforced": not bool(cv.get("not_null_violations")),
        "silver_allowed_statuses_enforced": int(cv.get("invalid_status_count", 0)) == 0,
        "silver_allowed_currencies_enforced": int(cv.get("invalid_currency_count", 0)) == 0,
        "silver_min_net_amount_enforced": int(cv.get("negative_net_count", 0)) == 0,
        "no_non_finite_amounts": no_non_finite,
        "no_raw_pii_in_silver_or_gold": not pii_leaked,
        "gold_rows_non_empty": stats["gold_count"] > 0 and stats["gold_bi_count"] > 0,
        "freshness_within_sla_24h": freshness_ok,
    }
    return {
        "dataset": contract["dataset"]["name"],
        "mode": "tables",
        "catalog": catalog,
        "schema": schema,
        "tables_checked": {
            "bronze": bronze_fqn,
            "silver": silver_fqn,
            "quarantine": quarantine_fqn,
            "gold": gold_fqn,
            "gold_bi": gold_bi_fqn,
            "fx_daily": fx_fqn,
        },
        "passed": all(checks.values()),
        "checks": checks,
        "unexpected_columns": unexpected_columns,
        "contract_violations": cv,
        "mismatches": {
            "silver_vs_gold": silver_gold_mismatches,
            "gold_vs_gold_bi": gold_bi_mismatches,
        },
        "metrics": {
            "bronze_input_rows": bronze_count,
            "silver_valid_rows": stats["silver_count"],
            "quarantined_rows": quarantine_count,
            "quarantine_ratio": round(quarantine_ratio, 6),
            "missing_bronze_order_ids_count": missing_bronze_order_ids_count,
            "bronze_null_order_id_count": int(stats.get("bronze_null_order_id_count", 0)),
            "unaccounted_null_order_id_count": unaccounted_null_order_id_count,
            "bronze_silver_mismatch_count": bronze_silver_mismatch_count,
            "brl_mismatch_count": brl_mismatch_count,
            "fx_rate_mismatch_count": fx_rate_mismatch_count,
            "pre_fx_history_orders_count": int(stats.get("pre_fx_history_orders_count", 0)),
            "pre_fx_history_buckets_count": int(stats.get("pre_fx_history_buckets_count", 0)),
            "gold_rows": stats["gold_count"],
            "gold_bi_rows": stats["gold_bi_count"],
            "silver_completed_net": silver_completed_net,
            "gold_net": gold_net,
            "gold_bi_net": gold_bi_net,
            "latest_ingested_at_utc": latest_ts.isoformat() if latest_ts else None,
            "freshness_age_hours": freshness_age_hours,
            "freshness_sla_hours": freshness_sla_hours,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Medallion Data Quality gate")
    parser.add_argument("--contract", required=True, help="Path to YAML data contract")
    parser.add_argument("--mode", default="local", choices=["local", "ci", "tables"])
    parser.add_argument("--catalog", default="", help="Unity Catalog catalog (required for --mode tables)")
    parser.add_argument("--schema", default="", help="Unity Catalog schema (required for --mode tables)")
    parser.add_argument("--output", default="", help="Optional path to write JSON proof")
    args = parser.parse_args(argv)

    contract_path = _resolve_contract_path(args.contract)
    if args.mode == "tables":
        result = evaluate_tables_contract(contract_path, catalog=args.catalog, schema=args.schema)
    else:
        result = evaluate_contract(contract_path)

    payload = json.dumps(result, indent=2)
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    _rc = main(sys.argv[1:])
    if _rc != 0:
        raise SystemExit(_rc)
