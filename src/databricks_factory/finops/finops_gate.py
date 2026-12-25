"""FinOps Policy Gate (L1/L2) for Databricks DABs & Agentic Token Budgets.

Validates cost-governance guardrails before any Azure DevOps / GitHub Actions deploy:
- Serverless compute enforced by default on pipelines and jobs
- No `continuous: true` pipelines in dev/default templates (prevents runaway DBUs)
- Mandatory FinOps budget contract (`finops_budget.yaml`) with cost_center, tags & thresholds
- Positive, bounded DBU / USD / per-demand token budgets
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml


def evaluate_finops(repo_root: Path, budget_path: Path) -> dict[str, Any]:
    budget = yaml.safe_load(budget_path.read_text(encoding="utf-8"))
    guardrails = budget.get("databricks_guardrails", {})
    token_rules = budget.get("agentic_token_guardrails", {})

    findings: list[str] = []
    checked_resources: list[str] = []

    required_tags = [str(t) for t in (budget.get("required_tags") or [])]
    tag_findings: list[str] = []

    def _check_resource_tags(kind: str, name: str, resource_def: dict[str, Any]) -> None:
        tags = resource_def.get("tags") or {}
        if not isinstance(tags, dict):
            tags = {}
        missing = [t for t in required_tags if not str(tags.get(t) or "").strip()]
        if missing:
            msg = f"{kind}:{name} missing required FinOps tags: {', '.join(missing)}"
            findings.append(msg)
            tag_findings.append(msg)

    resources_dir = repo_root / "resources"
    for yml_file in sorted(resources_dir.glob("*.yml")):
        doc = yaml.safe_load(yml_file.read_text(encoding="utf-8")) or {}
        res = doc.get("resources", {})

        for name, pipe in (res.get("pipelines") or {}).items():
            checked_resources.append(f"pipeline:{name}")
            if guardrails.get("require_serverless_default") and not pipe.get("serverless", False):
                findings.append(f"pipeline:{name} must set serverless: true for FinOps efficiency")
            if guardrails.get("disallow_continuous_in_dev") and pipe.get("continuous", False):
                findings.append(f"pipeline:{name} has continuous: true (disallowed by dev FinOps policy)")
            _check_resource_tags("pipeline", name, pipe)

        for name, job in (res.get("jobs") or {}).items():
            checked_resources.append(f"job:{name}")
            has_serverless_env = bool(job.get("environments"))
            has_classic_cluster = bool(job.get("job_clusters")) or any(
                "new_cluster" in t for t in (job.get("tasks") or [])
            )
            if guardrails.get("require_serverless_default") and has_classic_cluster and not has_serverless_env:
                findings.append(f"job:{name} uses classic cluster without serverless environment")
            _check_resource_tags("job", name, job)

    has_cost_center = bool(budget.get("cost_center"))
    has_required_tags = len(budget.get("required_tags") or []) >= 3
    dbu_cap_ok = float(guardrails.get("max_daily_dbu_dev", 0)) > 0
    usd_cap_ok = float(guardrails.get("max_monthly_usd_dev", 0)) > 0
    token_cap_ok = float(token_rules.get("max_estimated_usd_per_demand", 0)) > 0

    if not has_cost_center:
        findings.append("finops_budget.yaml missing cost_center")
    if not has_required_tags:
        findings.append("finops_budget.yaml must define at least 3 required_tags")
    if not (dbu_cap_ok and usd_cap_ok and token_cap_ok):
        findings.append("finops_budget.yaml must declare positive DBU, USD, and per-demand token caps")

    checks = {
        "serverless_and_non_continuous_enforced": len(
            [f for f in findings if f.startswith(("pipeline:", "job:")) and "missing required FinOps tags" not in f]
        ) == 0,
        "resource_required_tags_enforced": len(tag_findings) == 0 and len(checked_resources) > 0,
        "cost_center_and_tags_defined": has_cost_center and has_required_tags,
        "dbu_and_usd_caps_configured": dbu_cap_ok and usd_cap_ok,
        "agentic_token_budget_configured": token_cap_ok,
    }

    return {
        "project": budget.get("project"),
        "cost_center": budget.get("cost_center"),
        "passed": all(checks.values()) and len(findings) == 0,
        "checked_resources": checked_resources,
        "checks": checks,
        "budgets": {
            "max_daily_dbu_dev": guardrails.get("max_daily_dbu_dev"),
            "max_monthly_usd_dev": guardrails.get("max_monthly_usd_dev"),
            "max_monthly_usd_prod": guardrails.get("max_monthly_usd_prod"),
            "max_estimated_usd_per_demand": token_rules.get("max_estimated_usd_per_demand"),
        },
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Databricks & Agentic FinOps Gate")
    parser.add_argument("--repo-root", default=".", help="Repository root containing resources/")
    parser.add_argument(
        "--budget",
        default="src/databricks_factory/contracts/finops_budget.yaml",
        help="Path to FinOps budget policy YAML",
    )
    args = parser.parse_args(argv)

    result = evaluate_finops(Path(args.repo_root), Path(args.budget))
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
