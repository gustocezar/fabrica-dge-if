"""Rodada 3 — B6 (TDD): agendamento diário no orquestrador, email_notifications parametrizado em todos os jobs e FinOps falhando em ALERT e NO_DATA."""

from __future__ import annotations

from pathlib import Path

import yaml

from databricks_factory.finops import billing_usage_check as bcheck

REPO_ROOT = Path(__file__).resolve().parents[1]
BUDGET_PATH = REPO_ROOT / "src" / "databricks_factory" / "contracts" / "finops_budget.yaml"


def test_b6_orchestrator_has_daily_schedule_and_all_jobs_have_alert_notifications():
    bundle = yaml.safe_load((REPO_ROOT / "databricks.yml").read_text(encoding="utf-8"))
    assert "alert_email" in (bundle.get("variables") or {}), "databricks.yml deve declarar variável parametrizada alert_email"

    orch = yaml.safe_load((REPO_ROOT / "resources" / "orders_quality_job.job.yml").read_text(encoding="utf-8"))
    orch_job = orch["resources"]["jobs"]["orders_medallion_orchestrator"]
    assert orch_job.get("schedule"), "orders_medallion_orchestrator precisa de agendamento diário para cumprir SLA de 24h"
    assert orch_job["schedule"].get("pause_status") == "UNPAUSED"

    for job_file in (
        "orders_quality_job.job.yml",
        "orders_metrics_deploy.job.yml",
        "orders_fx_ptax_sync.job.yml",
        "orders_finops_billing.job.yml",
    ):
        doc = yaml.safe_load((REPO_ROOT / "resources" / job_file).read_text(encoding="utf-8"))
        for jname, jdef in (doc.get("resources", {}).get("jobs") or {}).items():
            notif = jdef.get("email_notifications") or {}
            on_fail = notif.get("on_failure") or []
            assert on_fail, f"Job '{jname}' em {job_file} não possui email_notifications.on_failure"


def test_b6_finops_job_parameters_fail_nonzero_on_alert_and_no_data():
    doc = yaml.safe_load((REPO_ROOT / "resources" / "orders_finops_billing.job.yml").read_text(encoding="utf-8"))
    params = doc["resources"]["jobs"]["orders_finops_billing_monitor"]["tasks"][0]["spark_python_task"]["parameters"]
    assert "--fail-on-alert" in params, f"Job FinOps deve passar --fail-on-alert para notificar falhas: {params}"
    assert "--fail-on-no-data" in params, f"Job FinOps deve passar --fail-on-no-data para notificar NO_DATA: {params}"

    # Comportamento real via main(): ALERT (21/25 DBU = 84%) -> exit 1
    rc_alert = bcheck.main([
        "--budget", str(BUDGET_PATH),
        "--mode", "simulated",
        "--environment", "dev",
        "--daily-dbu", "21",
        "--monthly-usd", "100",
        "--records-count", "5",
        "--fail-on-alert",
        "--fail-on-no-data",
    ])
    assert rc_alert == 1, f"ALERT com --fail-on-alert deveria encerrar com código 1, retornou {rc_alert}"

    # Comportamento real via main(): NO_DATA (0 registros) -> exit 1
    rc_nodata = bcheck.main([
        "--budget", str(BUDGET_PATH),
        "--mode", "simulated",
        "--environment", "dev",
        "--daily-dbu", "0",
        "--monthly-usd", "0",
        "--records-count", "0",
        "--fail-on-alert",
        "--fail-on-no-data",
    ])
    assert rc_nodata == 1, f"NO_DATA com --fail-on-no-data deveria encerrar com código 1, retornou {rc_nodata}"
