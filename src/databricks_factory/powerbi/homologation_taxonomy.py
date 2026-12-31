"""Unified Anti-False-Positive Homologation Taxonomy & Coverage Matrix (P1.4).

Enforces a single mutually exclusive taxonomy for every Power BI indicator:
  - `PENDING`     : Not translated or blocked by semantic/reference issues.
  - `TRANSLATED`  : SQL generated, but no confirmed execution results persisted yet.
  - `EXECUTED`    : Target SQL executed & persisted, but no Power BI Desktop reference provided.
  - `COMPARED`    : Values exist on both sides, but homologation gates are incomplete
                    (e.g., filter context not equivalent, lineage not 100% confirmed, or truncated).
  - `DIVERGENT`   : Compared under equivalent filter context with numeric diff > tolerance.
  - `HOMOLOGATED` : ONLY granted when ALL mandatory gates pass simultaneously:
                    translated + persisted non-truncated data + Desktop reference +
                    equivalent filter context + 100% confirmed lineage + diff <= tolerance.

Guarantees a single exact denominator for original report indicators and isolates any
`is_additional_demo_kpi=True` entries so demo snapshots never inflate homologation rates.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class HomologationState(StrEnum):
    PENDING = "PENDING"
    TRANSLATED = "TRANSLATED"
    EXECUTED = "EXECUTED"
    COMPARED = "COMPARED"
    DIVERGENT = "DIVERGENT"
    HOMOLOGATED = "HOMOLOGATED"


@dataclass
class HomologationInput:
    page: str
    visual_id: str
    measure: str
    translation_status: str = "pending"  # translated | partial | pending
    executed_rows_persisted: bool = False
    target_value: float | None = None
    desktop_reference_value: float | None = None
    filter_context_equivalent: bool = False
    lineage_all_confirmed: bool = False
    truncated: bool = False
    tolerance_pct: float = 0.01
    is_additional_demo_kpi: bool = False


@dataclass
class HomologationRecord:
    page: str
    visual_id: str
    measure: str
    state: HomologationState
    blocking_reasons: list[str] = field(default_factory=list)
    target_value: float | None = None
    desktop_reference_value: float | None = None
    abs_diff: float | None = None
    rel_diff_pct: float | None = None
    is_additional_demo_kpi: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "page": self.page,
            "visual_id": self.visual_id,
            "measure": self.measure,
            "state": self.state.value,
            "blocking_reasons": list(self.blocking_reasons),
            "target_value": self.target_value,
            "desktop_reference_value": self.desktop_reference_value,
            "abs_diff": self.abs_diff,
            "rel_diff_pct": self.rel_diff_pct,
            "is_additional_demo_kpi": self.is_additional_demo_kpi,
        }


def classify_indicator_homologation(item: HomologationInput) -> HomologationRecord:
    """Deterministically classify an indicator without ever inflating its homologation state."""
    reasons: list[str] = []

    if item.translation_status != "translated":
        reasons.append(f"TRANSLATION_{item.translation_status.upper()}")
        return HomologationRecord(
            page=item.page,
            visual_id=item.visual_id,
            measure=item.measure,
            state=HomologationState.PENDING,
            blocking_reasons=reasons,
            target_value=item.target_value,
            desktop_reference_value=item.desktop_reference_value,
            is_additional_demo_kpi=item.is_additional_demo_kpi,
        )

    if not item.executed_rows_persisted or item.target_value is None:
        reasons.append("MISSING_EXECUTION_DATA")
        return HomologationRecord(
            page=item.page,
            visual_id=item.visual_id,
            measure=item.measure,
            state=HomologationState.TRANSLATED,
            blocking_reasons=reasons,
            target_value=item.target_value,
            desktop_reference_value=item.desktop_reference_value,
            is_additional_demo_kpi=item.is_additional_demo_kpi,
        )

    if not math.isfinite(item.target_value):
        reasons.append("NON_FINITE_TARGET_VALUE")
        return HomologationRecord(
            page=item.page,
            visual_id=item.visual_id,
            measure=item.measure,
            state=HomologationState.DIVERGENT,
            blocking_reasons=reasons,
            target_value=item.target_value,
            desktop_reference_value=item.desktop_reference_value,
            is_additional_demo_kpi=item.is_additional_demo_kpi,
        )

    if item.desktop_reference_value is None:
        reasons.append("MISSING_DESKTOP_REFERENCE")
        if item.truncated:
            reasons.append("RESULT_TRUNCATED")
        if not item.lineage_all_confirmed:
            reasons.append("LINEAGE_NOT_CONFIRMED")
        return HomologationRecord(
            page=item.page,
            visual_id=item.visual_id,
            measure=item.measure,
            state=HomologationState.EXECUTED,
            blocking_reasons=reasons,
            target_value=item.target_value,
            desktop_reference_value=None,
            is_additional_demo_kpi=item.is_additional_demo_kpi,
        )

    abs_diff = abs(item.desktop_reference_value - item.target_value)
    rel_diff_pct = (
        0.0
        if abs_diff <= 1e-6
        else round(abs_diff / max(abs(item.desktop_reference_value), 1e-9) * 100.0, 6)
    )

    if not item.filter_context_equivalent:
        reasons.append("FILTER_CONTEXT_NOT_EQUIVALENT")
    if not item.lineage_all_confirmed:
        reasons.append("LINEAGE_NOT_CONFIRMED")
    if item.truncated:
        reasons.append("RESULT_TRUNCATED")

    if reasons:
        # Even if numbers happen to match, incomplete gates MUST block HOMOLOGATED.
        state = HomologationState.DIVERGENT if (item.filter_context_equivalent and rel_diff_pct > item.tolerance_pct) else HomologationState.COMPARED
        return HomologationRecord(
            page=item.page,
            visual_id=item.visual_id,
            measure=item.measure,
            state=state,
            blocking_reasons=reasons,
            target_value=item.target_value,
            desktop_reference_value=item.desktop_reference_value,
            abs_diff=abs_diff,
            rel_diff_pct=rel_diff_pct,
            is_additional_demo_kpi=item.is_additional_demo_kpi,
        )

    if rel_diff_pct > item.tolerance_pct:
        reasons.append("NUMERIC_DIVERGENCE_EXCEEDS_TOLERANCE")
        return HomologationRecord(
            page=item.page,
            visual_id=item.visual_id,
            measure=item.measure,
            state=HomologationState.DIVERGENT,
            blocking_reasons=reasons,
            target_value=item.target_value,
            desktop_reference_value=item.desktop_reference_value,
            abs_diff=abs_diff,
            rel_diff_pct=rel_diff_pct,
            is_additional_demo_kpi=item.is_additional_demo_kpi,
        )

    return HomologationRecord(
        page=item.page,
        visual_id=item.visual_id,
        measure=item.measure,
        state=HomologationState.HOMOLOGATED,
        blocking_reasons=[],
        target_value=item.target_value,
        desktop_reference_value=item.desktop_reference_value,
        abs_diff=abs_diff,
        rel_diff_pct=rel_diff_pct,
        is_additional_demo_kpi=item.is_additional_demo_kpi,
    )


def build_coverage_matrix(inputs: list[HomologationInput]) -> dict[str, Any]:
    """Build a single-denominator coverage matrix separating original vs additional demo KPIs."""
    counts: dict[str, int] = {state.value: 0 for state in HomologationState}
    original_records: list[dict[str, Any]] = []
    extra_records: list[dict[str, Any]] = []

    for item in inputs:
        rec = classify_indicator_homologation(item)
        if item.is_additional_demo_kpi:
            extra_records.append(rec.to_dict())
        else:
            counts[rec.state.value] += 1
            original_records.append(rec.to_dict())

    total_original = len(original_records)
    homologated_count = counts[HomologationState.HOMOLOGATED.value]
    homologation_pct = round((homologated_count / total_original) * 100.0, 2) if total_original > 0 else 0.0

    return {
        "denominator_definition": "distinct_original_report_items",
        "total_original_items": total_original,
        "counts_by_state": counts,
        "homologation_pct": homologation_pct,
        "all_homologated": total_original > 0 and homologated_count == total_original,
        "records": original_records,
        "additional_demo_kpis": extra_records,
    }
