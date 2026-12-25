"""Databricks FinOps Billing Usage Check (`system.billing.usage`) — Alerta >= 80% e bloqueio > 100%."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml


def build_billing_usage_sql(cost_center: str, project: str = "", days: int = 1) -> str:
    """Gera query SQL governada sobre `system.billing.usage` filtrada por tags FinOps."""
    cc_clean = cost_center.replace("'", "")
    proj_clean = project.replace("'", "")
    filters = [
        f"usage_date >= current_date() - INTERVAL {int(days)} DAYS",
        f"custom_tags['cost_center'] = '{cc_clean}'",
    ]
    if proj_clean:
        filters.append(f"custom_tags['project'] = '{proj_clean}'")
    where_clause = "\n  AND ".join(filters)
    return f"""SELECT
  COALESCE(SUM(u.usage_quantity), 0.0) AS total_dbu,
  COALESCE(SUM(u.usage_quantity * COALESCE(p.pricing.default, 0.0)), 0.0) AS estimated_usd
FROM system.billing.usage u
LEFT JOIN system.billing.list_prices p
  ON u.sku_name = p.sku_name
  AND u.cloud = p.cloud
  AND u.usage_end_time >= p.price_start_time
  AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
WHERE {where_clause}"""


def evaluate_billing_usage(
    budget_path: Path,
    daily_dbu: float,
    monthly_usd: float,
    environment: str = "dev",
) -> dict[str, Any]:
    """Compara consumo (DBUs diários e USD mensais) contra tetos de `finops_budget.yaml`."""
    budget = yaml.safe_load(budget_path.read_text(encoding="utf-8"))
    guardrails = budget.get("databricks_guardrails", {})
    alert_pct = float(guardrails.get("alert_threshold_pct", 80.0))

    max_daily_dbu = float(guardrails.get("max_daily_dbu_dev", 25.0))
    if environment == "prod":
        max_monthly_usd = float(guardrails.get("max_monthly_usd_prod", 2500.0))
    else:
        max_monthly_usd = float(guardrails.get("max_monthly_usd_dev", 300.0))

    daily_dbu_pct = round((float(daily_dbu) / max_daily_dbu) * 100.0, 2) if max_daily_dbu > 0 else 0.0
    monthly_usd_pct = round((float(monthly_usd) / max_monthly_usd) * 100.0, 2) if max_monthly_usd > 0 else 0.0
    max_util = max(daily_dbu_pct, monthly_usd_pct)

    alerts: list[str] = []
    if daily_dbu_pct >= alert_pct:
        alerts.append(f"Consumo diário de DBU em {daily_dbu_pct}% ({daily_dbu}/{max_daily_dbu} DBU; limite alerta={alert_pct}%).")
    if monthly_usd_pct >= alert_pct:
        alerts.append(f"Consumo mensal estimado em {monthly_usd_pct}% (${monthly_usd}/${max_monthly_usd}; limite alerta={alert_pct}%).")

    if max_util > 100.0:
        status = "EXCEEDED"
        passed = False
        alert = True
    elif max_util >= alert_pct:
        status = "ALERT"
        passed = True
        alert = True
    else:
        status = "OK"
        passed = True
        alert = False

    return {
        "project": budget.get("project"),
        "cost_center": budget.get("cost_center"),
        "environment": environment,
        "status": status,
        "passed": passed,
        "alert": alert,
        "alert_threshold_pct": alert_pct,
        "actual": {"daily_dbu": float(daily_dbu), "monthly_usd": float(monthly_usd)},
        "caps": {"max_daily_dbu": max_daily_dbu, "max_monthly_usd": max_monthly_usd},
        "utilization": {
            "daily_dbu_pct": daily_dbu_pct,
            "monthly_usd_pct": monthly_usd_pct,
            "max_utilization_pct": max_util,
        },
        "alerts": alerts,
    }


def query_billing_usage_spark(cost_center: str, project: str = "") -> tuple[float, float]:
    """Executa a consulta real em `system.billing.usage` via SparkSession ativa no Databricks."""
    from pyspark.sql import SparkSession  # type: ignore

    spark = SparkSession.builder.getOrCreate()
    day_row = spark.sql(build_billing_usage_sql(cost_center, project, days=1)).collect()[0]
    month_row = spark.sql(build_billing_usage_sql(cost_center, project, days=30)).collect()[0]
    return float(day_row["total_dbu"] or 0.0), float(month_row["estimated_usd"] or 0.0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FinOps Billing Usage Check (system.billing.usage)")
    parser.add_argument("--budget", default="src/databricks_factory/contracts/finops_budget.yaml")
    parser.add_argument("--mode", default="simulated", choices=["simulated", "spark"])
    parser.add_argument("--environment", default="dev", choices=["dev", "hml", "prod"])
    parser.add_argument("--daily-dbu", type=float, default=0.0)
    parser.add_argument("--monthly-usd", type=float, default=0.0)
    args = parser.parse_args(argv)

    budget_path = Path(args.budget)
    budget = yaml.safe_load(budget_path.read_text(encoding="utf-8"))
    if args.mode == "spark":
        daily_dbu, monthly_usd = query_billing_usage_spark(
            str(budget.get("cost_center", "")),
            str(budget.get("project", "")),
        )
    else:
        daily_dbu, monthly_usd = args.daily_dbu, args.monthly_usd

    res = evaluate_billing_usage(budget_path, daily_dbu=daily_dbu, monthly_usd=monthly_usd, environment=args.environment)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
