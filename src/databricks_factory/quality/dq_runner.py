"""Data Quality & Contract Evidence Runner (L2 sample mode + L3 Databricks tables mode)."""

from __future__ import annotations

import argparse
import inspect
import json
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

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
        "updated_at": "2026-12-20T13:00:00Z",
        "currency": "USD",
        "status": "COMPLETED",
        "gross_amount": 100.0,
        "discount_amount": 0.0,
    },
    {
        "order_id": "ORD-1003",
        "customer_id": "CUST-03",
        "customer_email": "carla@empresa.com",
        "order_date": "2026-12-20",
        "updated_at": "2026-12-20T14:00:00Z",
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


def _spark_table_loader(fqn: str) -> dict[str, Any]:
    """Lê metadados e linhas de uma tabela Unity Catalog via SparkSession ativa no Databricks."""
    from pyspark.sql import SparkSession  # type: ignore

    spark = SparkSession.builder.getOrCreate()
    df = spark.table(fqn)
    return {
        "columns": list(df.columns),
        "rows": [row.asDict(recursive=True) for row in df.collect()],
    }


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


def evaluate_tables_contract(
    contract_path: Path,
    catalog: str,
    schema: str,
    table_loader: Callable[[str], dict[str, Any]] | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Lê as tabelas reais Bronze, Silver, Gold e Quarentena no Unity Catalog e valida o contrato completo."""
    if not catalog or not schema:
        raise ValueError("Modo 'tables' exige --catalog e --schema preenchidos.")

    contract = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
    layers = contract["dataset"]["medallion_layers"]
    bronze_fqn = f"{catalog}.{schema}.{layers['bronze']}"
    silver_fqn = f"{catalog}.{schema}.{layers['silver']}"
    gold_fqn = f"{catalog}.{schema}.{layers['gold']}"
    quarantine_fqn = f"{catalog}.{schema}.{layers.get('quarantine', 'silver_orders_quarantine')}"

    loader = table_loader or _spark_table_loader
    bronze_tbl = loader(bronze_fqn)
    silver_tbl = loader(silver_fqn)
    gold_tbl = loader(gold_fqn)
    quarantine_tbl = loader(quarantine_fqn)

    bronze_rows = bronze_tbl.get("rows") or []
    silver_rows = silver_tbl.get("rows") or []
    gold_rows = gold_tbl.get("rows") or []
    quarantine_rows = quarantine_tbl.get("rows") or []

    bronze_count = len(bronze_rows)
    quarantine_count = len(quarantine_rows)
    quarantine_ratio = (quarantine_count / bronze_count) if bronze_count > 0 else (1.0 if quarantine_count > 0 else 0.0)
    max_q = float(contract["quality_thresholds"]["max_quarantine_ratio"])

    silver_completed_net = round(
        sum(float(r.get("net_amount") or 0.0) for r in silver_rows if str(r.get("status") or "").upper() == "COMPLETED"),
        2,
    )
    gold_net = round(sum(float(r.get("net_revenue") or 0.0) for r in gold_rows), 2)
    tolerance = float(contract["quality_thresholds"]["reconciliation_tolerance"])
    reconciled = abs(silver_completed_net - gold_net) <= tolerance

    pii_cols = set(contract.get("governance", {}).get("pii_columns") or ["customer_email"])
    silver_cols = set(silver_tbl.get("columns") or [])
    gold_cols = set(gold_tbl.get("columns") or [])
    pii_leaked = bool((silver_cols | gold_cols) & pii_cols) or any(
        bool(set(r.keys()) & pii_cols) for r in silver_rows
    ) or any(bool(set(r.keys()) & pii_cols) for r in gold_rows)

    freshness_sla_hours = float(contract.get("sla", {}).get("freshness_hours", 24))
    ref_now = now_utc or datetime.now(UTC)
    timestamps = [
        ts
        for ts in (
            [_parse_ts_utc(r.get("_ingested_at")) for r in bronze_rows]
            + [_parse_ts_utc(r.get("updated_at")) for r in silver_rows]
        )
        if ts is not None
    ]
    latest_ts = max(timestamps) if timestamps else None
    freshness_age_hours = round((ref_now - latest_ts).total_seconds() / 3600.0, 4) if latest_ts else None
    freshness_ok = freshness_age_hours is not None and freshness_age_hours <= freshness_sla_hours

    checks = {
        "quarantine_within_threshold": quarantine_ratio <= max_q,
        "silver_to_gold_reconciled": reconciled,
        "no_raw_pii_in_silver_or_gold": not pii_leaked,
        "gold_rows_non_empty": len(gold_rows) > 0,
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
        },
        "passed": all(checks.values()),
        "checks": checks,
        "metrics": {
            "bronze_input_rows": bronze_count,
            "silver_valid_rows": len(silver_rows),
            "quarantined_rows": quarantine_count,
            "quarantine_ratio": round(quarantine_ratio, 6),
            "gold_rows": len(gold_rows),
            "silver_completed_net": silver_completed_net,
            "gold_net": gold_net,
            "latest_timestamp_utc": latest_ts.isoformat() if latest_ts else None,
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
