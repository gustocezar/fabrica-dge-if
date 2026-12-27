"""v5.1.0 Maturity Gates (TDD): Portal staging completo, Azure Pipelines Java 17 + FinOps, cron Genie <=5d e README factual."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_portal_deploy_script_stages_extractor_and_apps_factory_portal_for_cloud_actions():
    script = (REPO_ROOT / "apps" / "factory_portal" / "deploy-databricks-app.sh").read_text(encoding="utf-8")
    assert "extract_model_semantics.py" in script, (
        "deploy-databricks-app.sh deve empacotar extract_model_semantics.py para pbi-parity funcionar no Databricks Apps"
    )
    assert "apps/factory_portal/server" in script or 'STAGE_DIR/apps/factory_portal' in script, (
        "deploy-databricks-app.sh deve espelhar server/config em apps/factory_portal/ para genie-parity-5way e bi-e2e-reconciliation"
    )


def test_azure_pipelines_pins_java_17_and_runs_billing_usage_check():
    az = (REPO_ROOT / "azure-pipelines.yml").read_text(encoding="utf-8")
    assert "JavaToolInstaller@0" in az or "JAVA_HOME_17_X64" in az, (
        "azure-pipelines.yml deve fixar Java 17 para compatibilidade com PySpark 4.0.5"
    )
    assert "billing_usage_check.py" in az, "azure-pipelines.yml deve exercitar billing_usage_check.py"


def test_weekly_workflow_runs_within_7d_genie_ttl_and_checks_freshness():
    wf = (REPO_ROOT / ".github" / "workflows" / "weekly-status-and-alerts.yml").read_text(encoding="utf-8")
    assert "genie-parity-validator.py" in wf
    assert "*/5" in wf or "1,4" in wf or "2,5" in wf, (
        "Workflow agendado deve rodar com intervalo <= 5 dias para renovar/alertar antes do vencimento de 7 dias da prova da Genie"
    )


def test_readme_reflects_v5_1_factual_status():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    versions = [tuple(int(x) for x in m) for m in re.findall(r"\bv(\d+)\.(\d+)\.(\d+)\b", readme)]
    assert any(v >= (5, 1, 0) for v in versions), (
        f"README.md deve refletir release >= v5.1.0 (encontradas: {versions})"
    )
    assert "40/40 Pytest" not in readme, "README.md não deve manter contagem desatualizada '40/40 Pytest'"
