"""Data Quality & Contract Evidence Runner (L2/L3 physical proof generator)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any
import yaml

from databricks_factory.transformations.orders_medallion import (
    aggregate_silver_to_gold,
    transform_bronze_to_silver,
)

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


def evaluate_contract(contract_path: Path) -> dict[str, Any]:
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Medallion Data Quality gate")
    parser.add_argument("--contract", required=True, help="Path to YAML data contract")
    parser.add_argument("--mode", default="local", choices=["local", "ci"])
    parser.add_argument("--output", default="", help="Optional path to write JSON proof")
    args = parser.parse_args(argv)

    result = evaluate_contract(Path(args.contract))
    payload = json.dumps(result, indent=2)
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
