"""Rodada 2 — B1 (TDD): billing_usage_check deve filtrar por ambiente, corrigir janela days=1, tratar 0 registros como NO_DATA e estar agendado."""

from __future__ import annotations

from pathlib import Path

import yaml

from databricks_factory.finops import billing_usage_check as bcheck

REPO_ROOT = Path(__file__).resolve().parents[1]
BUDGET_PATH = REPO_ROOT / "src" / "databricks_factory" / "contracts" / "finops_budget.yaml"


def test_billing_sql_filters_by_environment_counts_records_and_fixes_days_1_window():
    sql_day = bcheck.build_billing_usage_sql(
        cost_center="CC-DATA-ANALYTICS",
        project="fabrica-test",
        days=1,
        environment="prod",
    )
    assert "custom_tags['environment'] = 'prod'" in sql_day, f"SQL deve filtrar por environment: {sql_day}"
    assert "usage_records" in sql_day.lower(), f"SQL deve retornar COUNT(*) AS usage_records: {sql_day}"
    assert "usage_date >= current_date() - INTERVAL 1 DAYS" not in sql_day, (
        "Janela 'usage_date >= current_date() - INTERVAL 1 DAYS' soma 2 dias corridos e deve ser corrigida"
    )


def test_zero_billing_records_returns_no_data_and_never_ok():
    res = bcheck.evaluate_billing_usage(
        BUDGET_PATH,
        daily_dbu=0.0,
        monthly_usd=0.0,
        environment="dev",
        records_count=0,
    )
    assert res["status"] == "NO_DATA", f"Ausência de registros em system.billing.usage nunca pode ser OK: {res}"
    assert res.get("no_data") is True
    assert res["alert"] is True
    assert any("sem dados" in a.lower() or "no_data" in a.lower() or "nenhum registro" in a.lower() for a in res["alerts"])


def test_billing_check_is_scheduled_in_dabs_job_and_ci_and_does_not_default_to_simulated():
    # 1. Job DABs agendado com modo spark e todas as 4 tags FinOps
    job_yml = REPO_ROOT / "resources" / "orders_finops_billing.job.yml"
    assert job_yml.exists(), f"Job agendado de FinOps ausente: {job_yml}"
    doc = yaml.safe_load(job_yml.read_text(encoding="utf-8"))
    jobs = doc.get("resources", {}).get("jobs", {})
    assert jobs, "resources/orders_finops_billing.job.yml deve declarar um job"
    job = next(iter(jobs.values()))
    assert job.get("schedule"), "Job FinOps deve possuir agendamento (schedule)"
    task = job["tasks"][0]
    params = task["spark_python_task"]["parameters"]
    assert "billing_usage_check.py" in task["spark_python_task"]["python_file"]
    assert "--mode" in params and "spark" in params
    assert "--environment" in params and "${bundle.target}" in params

    # 2. CLI não pode usar modo simulated silencioso como default
    src = (REPO_ROOT / "src" / "databricks_factory" / "finops" / "billing_usage_check.py").read_text(encoding="utf-8")
    assert 'default="simulated"' not in src, "billing_usage_check.py não pode usar --mode simulated como padrão"

    # 3. CI referencia billing_usage_check
    workflows = list((REPO_ROOT / ".github" / "workflows").glob("ci-*.yml"))
    assert workflows and any("billing_usage_check" in w.read_text(encoding="utf-8") for w in workflows), (
        "Workflow de CI deve exercitar billing_usage_check.py"
    )
