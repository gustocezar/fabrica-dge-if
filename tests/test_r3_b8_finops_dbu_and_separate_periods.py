"""Rodada 3 — B8 (TDD): FinOps filtra usage_unit='DBU', avalia 24h e 30d separadamente para NO_DATA e rotula CI como teste de regra."""

from __future__ import annotations

from pathlib import Path

from databricks_factory.finops import billing_usage_check as bcheck

REPO_ROOT = Path(__file__).resolve().parents[1]
BUDGET_PATH = REPO_ROOT / "src" / "databricks_factory" / "contracts" / "finops_budget.yaml"


def test_b8_billing_sql_filters_dbu_usage_unit():
    sql = bcheck.build_billing_usage_sql(
        cost_center="CC-DATA-ANALYTICS",
        project="fabrica-test",
        days=1,
        environment="dev",
    )
    assert "usage_unit = 'DBU'" in sql or "usage_unit='DBU'" in sql, (
        f"build_billing_usage_sql deve filtrar usage_unit = 'DBU' ao somar total_dbu: {sql}"
    )


def test_b8_separate_daily_and_monthly_no_data_detection():
    """Se houver registros no mês (30d) mas 0 nas últimas 24h, o dia NÃO pode aparecer como OK."""
    res = bcheck.evaluate_billing_usage(
        BUDGET_PATH,
        daily_dbu=0.0,
        monthly_usd=45.0,
        environment="dev",
        daily_records_count=0,
        monthly_records_count=12,
    )
    assert res["status"] == "NO_DATA", (
        f"Com 0 registros nas últimas 24h e 12 no mês, resultado deveria ser NO_DATA (nunca OK): {res}"
    )
    assert res["no_data"] is True
    assert res["alert"] is True
    assert res["periods"]["daily_24h"]["status"] == "NO_DATA"
    assert res["periods"]["monthly_30d"]["status"] == "OK"


def test_b8_ci_describes_simulated_billing_check_as_policy_rule_test_not_live_measurement():
    workflows = list((REPO_ROOT / ".github" / "workflows").glob("ci-*.yml"))
    assert workflows
    for wf in workflows:
        txt = wf.read_text(encoding="utf-8")
        assert "billing_usage_check.py" in txt
        assert "teste da regra" in txt.lower() or "simulado" in txt.lower() or "policy rule test" in txt.lower(), (
            f"{wf.name} deve descrever explicitamente a chamada simulada de billing_usage_check como teste da regra (não medição)"
        )
