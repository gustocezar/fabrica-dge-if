"""Databricks FinOps Billing Usage Check (`system.billing.usage`) — Alerta >= 80%, bloqueio > 100% e detecção de NO_DATA."""

from __future__ import annotations

import argparse
import inspect
import json
import sys
from pathlib import Path
from typing import Any

import yaml


def _resolve_budget_path(raw_path: str) -> Path:
    """Resolve `finops_budget.yaml` em execução local ou Databricks Serverless `spark_python_task`."""
    cand = Path(raw_path)
    if cand.exists():
        return cand
    script_file = globals().get("__file__") or inspect.getsourcefile(_resolve_budget_path) or sys.argv[0]
    script_dir = Path(script_file).resolve().parent
    for base in (script_dir.parents[2], script_dir.parent, Path.cwd()):
        p1 = base / raw_path
        if p1.exists():
            return p1
        p2 = base / "contracts" / Path(raw_path).name
        if p2.exists():
            return p2
    return cand


def build_billing_usage_sql(
    cost_center: str,
    project: str = "",
    days: int = 1,
    environment: str = "",
) -> str:
    """Gera query SQL governada sobre `system.billing.usage` filtrada por tags FinOps e ambiente.

    Usa janela rolante por `usage_end_time` (`days * 24 HOURS`) para que `days=1` represente
    exatamente 24 horas (evitando somar dois dias corridos com `usage_date >= current_date() - 1`).
    Também retorna `COUNT(*) AS usage_records` para distinguir consumo zero real de ausência de dados
    (latência de faturamento ou tags serverless ainda não atribuídas via budget policy em `custom_tags`).
    """
    cc_clean = cost_center.replace("'", "")
    proj_clean = project.replace("'", "")
    env_clean = environment.replace("'", "")
    hours = max(1, int(days)) * 24

    filters = [
        f"u.usage_end_time >= current_timestamp() - INTERVAL {hours} HOURS",
        f"u.custom_tags['cost_center'] = '{cc_clean}'",
    ]
    if proj_clean:
        filters.append(f"u.custom_tags['project'] = '{proj_clean}'")
    if env_clean:
        filters.append(f"u.custom_tags['environment'] = '{env_clean}'")
    where_clause = "\n  AND ".join(filters)
    return f"""SELECT
  COUNT(*) AS usage_records,
  COALESCE(SUM(CASE WHEN u.usage_unit = 'DBU' THEN u.usage_quantity ELSE 0.0 END), 0.0) AS total_dbu,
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
    records_count: int | None = None,
    daily_records_count: int | None = None,
    monthly_records_count: int | None = None,
    fail_on_no_data: bool = False,
    fail_on_alert: bool = False,
) -> dict[str, Any]:
    """Compara consumo (DBUs diários e USD mensais) contra tetos de `finops_budget.yaml`.

    Avalia as janelas de 24h e 30d separadamente: se `daily_records_count == 0` ou
    `monthly_records_count == 0` (ou `records_count == 0`), classifica como `NO_DATA` (nunca `OK`).
    """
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
    daily_no_data = (daily_records_count is not None and int(daily_records_count) == 0) or (
        daily_records_count is None and records_count is not None and int(records_count) == 0
    )
    monthly_no_data = (monthly_records_count is not None and int(monthly_records_count) == 0) or (
        monthly_records_count is None and records_count is not None and int(records_count) == 0
    )
    no_data = daily_no_data or monthly_no_data

    def _period_status(pct: float, is_no_data: bool) -> str:
        if is_no_data:
            return "NO_DATA"
        if pct > 100.0:
            return "EXCEEDED"
        if pct >= alert_pct:
            return "ALERT"
        return "OK"

    daily_status = _period_status(daily_dbu_pct, daily_no_data)
    monthly_status = _period_status(monthly_usd_pct, monthly_no_data)

    if daily_no_data:
        alerts.append(
            f"Sem dados nas últimas 24h (NO_DATA): nenhum registro encontrado em system.billing.usage "
            f"para environment='{environment}' na janela diária."
        )
    elif daily_dbu_pct >= alert_pct:
        alerts.append(
            f"Consumo diário de DBU em {daily_dbu_pct}% ({daily_dbu}/{max_daily_dbu} DBU; limite alerta={alert_pct}%)."
        )

    if monthly_no_data:
        alerts.append(
            f"Sem dados nos últimos 30 dias (NO_DATA): nenhum registro encontrado em system.billing.usage "
            f"para environment='{environment}' na janela mensal."
        )
    elif monthly_usd_pct >= alert_pct:
        alerts.append(
            f"Consumo mensal estimado em {monthly_usd_pct}% (${monthly_usd}/${max_monthly_usd}; limite alerta={alert_pct}%)."
        )

    if max_util > 100.0:
        status = "EXCEEDED"
        passed = False
        alert = True
    elif no_data:
        status = "NO_DATA"
        passed = not fail_on_no_data
        alert = True
    elif max_util >= alert_pct:
        status = "ALERT"
        passed = not fail_on_alert
        alert = True
    else:
        status = "OK"
        passed = True
        alert = False

    total_records = (
        records_count
        if records_count is not None
        else (
            (int(daily_records_count or 0) + int(monthly_records_count or 0))
            if (daily_records_count is not None or monthly_records_count is not None)
            else None
        )
    )

    return {
        "project": budget.get("project"),
        "cost_center": budget.get("cost_center"),
        "environment": environment,
        "status": status,
        "no_data": no_data,
        "records_count": total_records,
        "daily_records_count": daily_records_count,
        "monthly_records_count": monthly_records_count,
        "periods": {
            "daily_24h": {"status": daily_status, "records_count": daily_records_count, "dbu": float(daily_dbu), "utilization_pct": daily_dbu_pct},
            "monthly_30d": {"status": monthly_status, "records_count": monthly_records_count, "usd": float(monthly_usd), "utilization_pct": monthly_usd_pct},
        },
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


def query_billing_usage_spark(
    cost_center: str,
    project: str = "",
    environment: str = "dev",
) -> tuple[float, float, int, int]:
    """Executa a consulta real em `system.billing.usage` via SparkSession ativa no Databricks (24h e 30d separados)."""
    from pyspark.sql import SparkSession  # type: ignore

    spark = SparkSession.builder.getOrCreate()
    day_row = spark.sql(build_billing_usage_sql(cost_center, project, days=1, environment=environment)).collect()[0]
    month_row = spark.sql(build_billing_usage_sql(cost_center, project, days=30, environment=environment)).collect()[0]
    daily_records = int(day_row["usage_records"] or 0)
    monthly_records = int(month_row["usage_records"] or 0)
    return float(day_row["total_dbu"] or 0.0), float(month_row["estimated_usd"] or 0.0), daily_records, monthly_records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FinOps Billing Usage Check (system.billing.usage)")
    parser.add_argument("--budget", default="src/databricks_factory/contracts/finops_budget.yaml")
    parser.add_argument("--mode", default="spark", choices=["spark", "simulated"])
    parser.add_argument("--environment", default="dev", choices=["dev", "hml", "prod"])
    parser.add_argument("--daily-dbu", type=float, default=0.0)
    parser.add_argument("--monthly-usd", type=float, default=0.0)
    parser.add_argument("--records-count", type=int, default=None)
    parser.add_argument("--daily-records-count", type=int, default=None)
    parser.add_argument("--monthly-records-count", type=int, default=None)
    parser.add_argument("--fail-on-no-data", action="store_true")
    parser.add_argument("--fail-on-alert", action="store_true")
    args = parser.parse_args(argv)

    budget_path = _resolve_budget_path(args.budget)
    budget = yaml.safe_load(budget_path.read_text(encoding="utf-8"))
    daily_records: int | None = args.daily_records_count
    monthly_records: int | None = args.monthly_records_count
    records_count: int | None = args.records_count
    if args.mode == "spark":
        daily_dbu, monthly_usd, daily_records, monthly_records = query_billing_usage_spark(
            str(budget.get("cost_center", "")),
            str(budget.get("project", "")),
            environment=args.environment,
        )
        records_count = daily_records + monthly_records
    else:
        daily_dbu, monthly_usd = args.daily_dbu, args.monthly_usd
        if records_count is None and daily_records is None and monthly_records is None and daily_dbu == 0.0 and monthly_usd == 0.0:
            records_count = 0

    res = evaluate_billing_usage(
        budget_path,
        daily_dbu=daily_dbu,
        monthly_usd=monthly_usd,
        environment=args.environment,
        records_count=records_count,
        daily_records_count=daily_records,
        monthly_records_count=monthly_records,
        fail_on_no_data=args.fail_on_no_data,
        fail_on_alert=args.fail_on_alert,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    _rc = main(sys.argv[1:])
    if _rc != 0:
        raise SystemExit(_rc)
