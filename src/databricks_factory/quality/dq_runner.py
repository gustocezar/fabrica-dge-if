"""Data Quality & Contract Evidence Runner (L2 sample mode + L3 Databricks Spark tables mode)."""

from __future__ import annotations

import argparse
import inspect
import json
import math
import sys
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

CURRENCY_TO_COUNTRY: dict[str, str] = {
    "BRL": "BR",
    "USD": "US",
    "MXN": "MX",
}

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
) -> dict[str, Any]:
    """Calcula todas as estatísticas de qualidade e contrato via agregações no Spark (zero coleta de linhas brutas)."""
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
        + _count_non_finite_spark(gold_bi_df, ("gross_revenue", "net_revenue", "gross_revenue_brl", "net_revenue_brl"))
    )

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
        + _count_non_finite_rows(gold_bi_rows, ("gross_revenue", "net_revenue", "gross_revenue_brl", "net_revenue_brl"))
    )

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

    if table_loader is not None:
        stats = _extract_stats_from_dict_tables(
            table_loader(bronze_fqn),
            table_loader(silver_fqn),
            table_loader(gold_fqn),
            table_loader(gold_bi_fqn),
            table_loader(quarantine_fqn),
            contract=contract,
        )
    else:
        spark_loader = df_loader or _spark_df_loader
        stats = _extract_stats_from_spark_dfs(
            spark_loader(bronze_fqn),
            spark_loader(silver_fqn),
            spark_loader(gold_fqn),
            spark_loader(gold_bi_fqn),
            spark_loader(quarantine_fqn),
            contract=contract,
        )

    bronze_count = stats["bronze_count"]
    quarantine_count = stats["quarantine_count"]
    quarantine_ratio = (quarantine_count / bronze_count) if bronze_count > 0 else (1.0 if quarantine_count > 0 else 0.0)
    max_q = float(contract["quality_thresholds"]["max_quarantine_ratio"])
    tolerance = float(contract["quality_thresholds"]["reconciliation_tolerance"])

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
    checks = {
        "quarantine_within_threshold": quarantine_ratio <= max_q,
        "silver_to_gold_reconciled": silver_gold_ok,
        "gold_bi_reconciled": gold_bi_ok,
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
