"""Deterministic L2 tests for Databricks & Agentic FinOps Guardrails."""

from pathlib import Path

from databricks_factory.finops.finops_gate import evaluate_finops


def test_finops_gate_passes_for_serverless_medallion_bundle() -> None:
    report = evaluate_finops(
        repo_root=Path("."),
        budget_path=Path("src/databricks_factory/contracts/finops_budget.yaml"),
    )
    assert report["passed"] is True
    assert report["findings"] == []
    assert "pipeline:orders_medallion_sdp" in report["checked_resources"]
    assert "job:orders_medallion_orchestrator" in report["checked_resources"]
    assert report["checks"]["serverless_and_non_continuous_enforced"] is True
    assert report["checks"]["agentic_token_budget_configured"] is True
