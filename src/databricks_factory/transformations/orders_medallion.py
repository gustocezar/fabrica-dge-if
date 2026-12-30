"""Deterministic Medallion transformations (Bronze -> Silver -> Gold).

WHY: Separating pure transformation rules from Spark/SDP orchestration lets
agents run deterministic L2 unit & data-quality proofs locally via pytest
before executing L3 runs on Databricks Serverless compute.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

ALLOWED_STATUSES = {"COMPLETED", "REFUNDED", "CANCELLED"}
ALLOWED_CURRENCIES = {"BRL", "USD", "MXN"}
ISO_DATE_OR_TS_RE = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}(?:[T ][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|[+-][0-9]{2}:[0-9]{2})?)?$"
)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", re.IGNORECASE)


@dataclass(frozen=True)
class SilverSplitResult:
    valid_records: list[dict[str, Any]]
    quarantined_records: list[dict[str, Any]]


def hash_pii(value: str | None) -> str | None:
    """Hash PII deterministically using SHA-256 for Silver governance."""
    if value is None or not str(value).strip():
        return None
    normalized = str(value).strip().lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _mask_email_text(value: str, *, hash_exact: bool = False) -> str:
    """Mascara qualquer texto com formato de e-mail para evitar vazamento de PII em Silver ou Quarentena."""
    if not value:
        return value
    if hash_exact and EMAIL_RE.fullmatch(value.strip()):
        digest = hash_pii(value) or ""
        return f"email_sha256:{digest[:16]}"
    return EMAIL_RE.sub("[REDACTED_EMAIL]", value)


def _mask_order_id(value: str) -> str:
    """Mascara order_id determinística e identicamente ao Spark quando contém formato de e-mail (A6)."""
    s = value.strip()
    if s and EMAIL_RE.search(s):
        digest = hash_pii(s) or ""
        return f"email_sha256:{digest[:16]}"
    return s


def _sanitize_quarantined_record(
    row: dict[str, Any],
    *,
    reason: str,
    order_id: str,
    customer_id: str,
    order_date: str,
    updated_at: str,
    currency: str,
    status: str,
    gross_amount: float | None = None,
    discount_amount: float | None = None,
    net_amount: float | None = None,
) -> dict[str, Any]:
    """Projeta apenas colunas da allowlist na quarentena, mascara e-mails e nunca grava status fora da allowlist."""
    safe_status = status if status in ALLOWED_STATUSES else "INVALID_STATUS"
    return {
        "order_id": _mask_order_id(order_id),
        "customer_id": _mask_email_text(customer_id, hash_exact=True),
        "customer_email_hash": hash_pii(row.get("customer_email")),
        "order_date": order_date[:10] if order_date else "",
        "updated_at": updated_at,
        "currency": _mask_email_text(currency),
        "status": safe_status,
        "gross_amount": gross_amount,
        "discount_amount": discount_amount,
        "net_amount": net_amount,
        "_quarantine_reason": reason,
    }


def _parse_utc_timestamp(value: str) -> datetime | None:
    raw = value.strip()
    if not raw or not ISO_DATE_OR_TS_RE.fullmatch(raw):
        return None
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return dt.astimezone(UTC) if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def transform_bronze_to_silver(
    raw_orders: list[dict[str, Any]],
    *,
    reference_now: datetime | None = None,
) -> SilverSplitResult:
    """Clean, deduplicate by latest UTC updated_at, mask PII, and quarantine invalid rows.

    DECISION: Deduplication keeps the latest UTC `updated_at` per `order_id` so
    re-ingesting overlapping Bronze batches remains strictly idempotent.
    """
    now_utc = reference_now.astimezone(UTC) if reference_now is not None else datetime.now(UTC)
    max_allowed_ts = now_utc + timedelta(days=1)
    max_allowed_date = (now_utc + timedelta(days=1)).date()
    deduped: dict[str, tuple[datetime, dict[str, Any]]] = {}
    quarantined: list[dict[str, Any]] = []

    for row in raw_orders:
        order_id = str(row.get("order_id") or "").strip()
        customer_id = str(row.get("customer_id") or "").strip()
        currency = str(row.get("currency") or "").strip().upper()
        status = str(row.get("status") or "").strip().upper()
        order_date = str(row.get("order_date") or "").strip()
        updated_at = str(row.get("updated_at") or order_date).strip()

        raw_gross = row.get("gross_amount")
        raw_disc = row.get("discount_amount")
        if raw_gross is None or (isinstance(raw_gross, str) and not raw_gross.strip()):
            quarantined.append(
                _sanitize_quarantined_record(
                    row,
                    reason="missing_gross_amount",
                    order_id=order_id,
                    customer_id=customer_id,
                    order_date=order_date,
                    updated_at=updated_at,
                    currency=currency,
                    status=status,
                )
            )
            continue

        try:
            gross_float = float(raw_gross)
            disc_float = float(0.0 if raw_disc is None or (isinstance(raw_disc, str) and not raw_disc.strip()) else raw_disc)
        except (TypeError, ValueError):
            quarantined.append(
                _sanitize_quarantined_record(
                    row,
                    reason="non_numeric_amount",
                    order_id=order_id,
                    customer_id=customer_id,
                    order_date=order_date,
                    updated_at=updated_at,
                    currency=currency,
                    status=status,
                )
            )
            continue

        if not math.isfinite(gross_float) or not math.isfinite(disc_float):
            quarantined.append(
                _sanitize_quarantined_record(
                    row,
                    reason="non_finite_amount",
                    order_id=order_id,
                    customer_id=customer_id,
                    order_date=order_date,
                    updated_at=updated_at,
                    currency=currency,
                    status=status,
                )
            )
            continue

        gross_amount = round(gross_float, 2)
        discount_amount = round(disc_float, 2)
        net_amount = round(gross_amount - discount_amount, 2)

        # Validate contract invariants (A5: códigos fixos em _quarantine_reason, ISO estrito e limite de futuro)
        reasons: list[str] = []
        if not order_id:
            reasons.append("missing_order_id")
        elif EMAIL_RE.search(order_id):
            reasons.append("invalid_order_id_pii")
        if not customer_id:
            reasons.append("missing_customer_id")
        if not currency:
            reasons.append("missing_currency")
        elif currency not in ALLOWED_CURRENCIES:
            reasons.append("unsupported_currency")
        if status not in ALLOWED_STATUSES:
            reasons.append("invalid_status")
        if gross_amount < 0:
            reasons.append("negative_gross_amount")
        if discount_amount < 0:
            reasons.append("negative_discount_amount")
        if net_amount < 0:
            reasons.append("negative_net_amount")

        if not ISO_DATE_OR_TS_RE.fullmatch(order_date):
            reasons.append("invalid_order_date")
        else:
            try:
                parsed_od = date.fromisoformat(order_date[:10])
                if parsed_od > max_allowed_date:
                    reasons.append("future_order_date")
            except ValueError:
                reasons.append("invalid_order_date")

        updated_ts = _parse_utc_timestamp(updated_at)
        if updated_ts is None:
            reasons.append("invalid_updated_at")
        elif updated_ts > max_allowed_ts:
            reasons.append("future_updated_at")

        if reasons:
            quarantined.append(
                _sanitize_quarantined_record(
                    row,
                    reason=",".join(reasons),
                    order_id=order_id,
                    customer_id=customer_id,
                    order_date=order_date,
                    updated_at=updated_at,
                    currency=currency,
                    status=status,
                    gross_amount=gross_amount,
                    discount_amount=discount_amount,
                    net_amount=net_amount,
                )
            )
            continue

        assert updated_ts is not None
        cleaned = {
            "order_id": order_id,
            "customer_id": _mask_email_text(customer_id, hash_exact=True),
            "customer_email_hash": hash_pii(row.get("customer_email")),
            "order_date": order_date[:10],
            "updated_at": updated_ts.isoformat().replace("+00:00", "Z"),
            "currency": _mask_email_text(currency),
            "status": _mask_email_text(status),
            "gross_amount": gross_amount,
            "discount_amount": discount_amount,
            "net_amount": net_amount,
        }

        existing = deduped.get(order_id)
        if existing is None or updated_ts >= existing[0]:
            deduped[order_id] = (updated_ts, cleaned)

    valid = sorted((rec for _, rec in deduped.values()), key=lambda r: (r["order_date"], r["order_id"]))
    return SilverSplitResult(valid_records=valid, quarantined_records=quarantined)


def aggregate_silver_to_gold(silver_orders: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate COMPLETED Silver orders into Gold daily revenue metrics.

    DECISION: Only COMPLETED orders contribute to revenue KPIs; CANCELLED and
    REFUNDED orders remain queryable in Silver for operational audits.
    """
    buckets: dict[tuple[str, str], dict[str, Any]] = defaultdict(
        lambda: {"order_count": 0, "gross_revenue": 0.0, "net_revenue": 0.0}
    )

    for row in silver_orders:
        if row.get("status") != "COMPLETED":
            continue
        key = (row["order_date"], row["currency"])
        bucket = buckets[key]
        bucket["order_count"] += 1
        bucket["gross_revenue"] = round(bucket["gross_revenue"] + float(row["gross_amount"]), 2)
        bucket["net_revenue"] = round(bucket["net_revenue"] + float(row["net_amount"]), 2)

    gold_rows = [
        {
            "order_date": order_date,
            "currency": currency,
            "order_count": metrics["order_count"],
            "gross_revenue": metrics["gross_revenue"],
            "net_revenue": metrics["net_revenue"],
        }
        for (order_date, currency), metrics in sorted(buckets.items())
    ]
    return gold_rows
