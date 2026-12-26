"""Rodada 2 — A1 (TDD): o SQL referenciado por orders_metrics_deploy.job.yml para dev/hml/prod não pode conter '${'."""

from __future__ import annotations

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
JOB_YML = REPO_ROOT / "resources" / "orders_metrics_deploy.job.yml"
TEMPLATE_SQL = REPO_ROOT / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql"


def test_orders_metrics_deploy_job_references_rendered_sql_without_unresolved_placeholders():
    bundle = yaml.safe_load((REPO_ROOT / "databricks.yml").read_text(encoding="utf-8"))
    job_doc = yaml.safe_load(JOB_YML.read_text(encoding="utf-8"))
    task = job_doc["resources"]["jobs"]["orders_metrics_deploy"]["tasks"][0]
    raw_path = str(task["sql_task"]["file"]["path"])

    template_text = TEMPLATE_SQL.read_text(encoding="utf-8")

    for target, expected_source in (
        ("dev", "main.orders_medallion_dev.gold_orders_daily"),
        ("hml", "hml_analytics.orders_medallion_hml.gold_orders_daily"),
        ("prod", "prod_analytics.orders_medallion.gold_orders_daily"),
    ):
        target_vars = bundle["targets"][target]["variables"]
        assert f"{target_vars['catalog']}.{target_vars['schema']}.gold_orders_daily" == expected_source

        resolved_rel = raw_path.replace("${bundle.target}", target)
        sql_file = (JOB_YML.parent / resolved_rel).resolve()
        assert sql_file.exists(), f"Arquivo SQL do job não encontrado para target={target}: {sql_file}"

        sql_text = sql_file.read_text(encoding="utf-8")
        assert "${" not in sql_text, (
            f"SQL enviado ao SQL Warehouse para target={target} ainda contém placeholder não resolvido '${{': {sql_file}"
        )
        assert f"source: {expected_source}" in sql_text, (
            f"SQL para target={target} deveria ter 'source: {expected_source}'"
        )
        if target != "dev":
            assert "orders_medallion_dev" not in sql_text, f"Vazamento de dev em {sql_file}"

        # Garante sincronia exata com o template canônico (zero drift entre template e targets)
        expected_rendered = (
            template_text
            .replace("${catalog}", target_vars["catalog"])
            .replace("${schema}", target_vars["schema"])
        )
        assert sql_text == expected_rendered, (
            f"SQL renderizado para target={target} divergiu do template canônico orders_executive.metric_view.sql"
        )
