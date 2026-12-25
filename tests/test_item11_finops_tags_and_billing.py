"""Item 11 (TDD): FinOps gate deve exigir as 4 required_tags em todos os recursos e billing_usage_check deve alertar >= 80%."""

from __future__ import annotations

import importlib
import shutil
from pathlib import Path

import yaml

from databricks_factory.finops.finops_gate import evaluate_finops

REPO_ROOT = Path(__file__).resolve().parents[1]
BUDGET_PATH = REPO_ROOT / "src" / "databricks_factory" / "contracts" / "finops_budget.yaml"


def test_finops_gate_fails_when_any_required_tag_is_missing_from_pipeline_or_job(tmp_path: Path):
    # Copia resources/ e remove uma tag obrigatória (ou testa diretamente o repo sem tags antes da correção)
    repo_copy = tmp_path / "repo"
    shutil.copytree(REPO_ROOT / "resources", repo_copy / "resources")

    # 1. Remove 'environment' do orders_metrics_deploy se existir
    m_yml = repo_copy / "resources" / "orders_metrics_deploy.job.yml"
    doc = yaml.safe_load(m_yml.read_text(encoding="utf-8"))
    jdef = doc["resources"]["jobs"]["orders_metrics_deploy"]
    jdef.setdefault("tags", {}).pop("environment", None)
    m_yml.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")

    res = evaluate_finops(repo_copy, BUDGET_PATH)
    assert res["passed"] is False, f"Gate deveria reprovar quando falta tag obrigatória! res={res}"
    assert any("tag" in f.lower() for f in res["findings"]), f"Findings sem menção a tags faltantes: {res['findings']}"


def test_finops_gate_passes_with_all_four_required_tags_on_every_resource():
    res = evaluate_finops(REPO_ROOT, BUDGET_PATH)
    assert res["passed"] is True, f"Recursos do repo precisam ter todas as 4 required_tags! findings={res['findings']}"
    assert res["checks"].get("resource_required_tags_enforced") is True


def test_billing_usage_check_alerts_at_80_pct_and_fails_above_100_pct():
    mod = importlib.import_module("databricks_factory.finops.billing_usage_check")
    sql = mod.build_billing_usage_sql(cost_center="CC-DATA-ANALYTICS", project="fabrica-dge-if-databricks", days=1)
    assert "system.billing.usage" in sql

    ok_res = mod.evaluate_billing_usage(BUDGET_PATH, daily_dbu=10.0, monthly_usd=100.0, environment="dev")
    assert ok_res["passed"] is True and ok_res["alert"] is False and ok_res["status"] == "OK"

    # 21 / 25 DBU = 84% >= 80% -> alerta obrigatório
    alert_res = mod.evaluate_billing_usage(BUDGET_PATH, daily_dbu=21.0, monthly_usd=100.0, environment="dev")
    assert alert_res["alert"] is True and alert_res["status"] == "ALERT" and alert_res["passed"] is True
    assert alert_res["utilization"]["daily_dbu_pct"] >= 80.0

    # 30 / 25 DBU = 120% > 100% -> excedido / reprovado
    exceed_res = mod.evaluate_billing_usage(BUDGET_PATH, daily_dbu=30.0, monthly_usd=350.0, environment="dev")
    assert exceed_res["alert"] is True and exceed_res["status"] == "EXCEEDED" and exceed_res["passed"] is False
