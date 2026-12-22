"""Deterministic L2 tests for Bronze -> Silver -> Gold Medallion rules."""

from pathlib import Path

from databricks_factory.quality.dq_runner import evaluate_contract
from databricks_factory.transformations.orders_medallion import (
    aggregate_silver_to_gold,
    transform_bronze_to_silver,
)


def test_silver_deduplicates_by_latest_updated_at_and_hashes_pii() -> None:
    raw = [
        {
            "order_id": "ORD-1",
            "customer_id": "C1",
            "customer_email": "User@Example.com",
            "order_date": "2026-12-20",
            "updated_at": "2026-12-20T09:00:00Z",
            "currency": "brl",
            "status": "completed",
            "gross_amount": 100.0,
            "discount_amount": 10.0,
        },
        {
            "order_id": "ORD-1",
            "customer_id": "C1",
            "customer_email": "user@example.com",
            "order_date": "2026-12-20",
            "updated_at": "2026-12-20T11:00:00Z",
            "currency": "BRL",
            "status": "COMPLETED",
            "gross_amount": 100.0,
            "discount_amount": 5.0,
        },
    ]
    result = transform_bronze_to_silver(raw)
    assert len(result.valid_records) == 1
    assert len(result.quarantined_records) == 0
    row = result.valid_records[0]
    assert row["net_amount"] == 95.0
    assert "customer_email" not in row
    assert len(row["customer_email_hash"]) == 64


def test_silver_quarantines_invalid_status_and_negative_net() -> None:
    raw = [
        {
            "order_id": "ORD-BAD",
            "customer_id": "C2",
            "order_date": "2026-12-20",
            "currency": "USD",
            "status": "UNKNOWN",
            "gross_amount": 10.0,
            "discount_amount": 50.0,
        }
    ]
    result = transform_bronze_to_silver(raw)
    assert result.valid_records == []
    assert len(result.quarantined_records) == 1
    reason = result.quarantined_records[0]["_quarantine_reason"]
    assert "invalid_status" in reason
    assert "negative_net_amount" in reason


def test_gold_aggregates_only_completed_orders_and_reconciles() -> None:
    raw = [
        {
            "order_id": "O1",
            "customer_id": "C1",
            "order_date": "2026-12-20",
            "currency": "BRL",
            "status": "COMPLETED",
            "gross_amount": 200.0,
            "discount_amount": 20.0,
        },
        {
            "order_id": "O2",
            "customer_id": "C2",
            "order_date": "2026-12-20",
            "currency": "BRL",
            "status": "CANCELLED",
            "gross_amount": 500.0,
            "discount_amount": 0.0,
        },
    ]
    silver = transform_bronze_to_silver(raw)
    gold = aggregate_silver_to_gold(silver.valid_records)
    assert gold == [
        {
            "order_date": "2026-12-20",
            "currency": "BRL",
            "order_count": 1,
            "gross_revenue": 200.0,
            "net_revenue": 180.0,
        }
    ]


def test_dq_contract_gate_passes() -> None:
    contract = Path("src/databricks_factory/contracts/orders_contract.yaml")
    report = evaluate_contract(contract)
    assert report["passed"] is True
    assert report["checks"]["silver_to_gold_reconciled"] is True
    assert report["checks"]["no_raw_pii_in_silver_or_gold"] is True
