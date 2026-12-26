"""Rodada 3 — B7 (TDD): orders_metrics_deploy deve encadear criação/sync de reference_fx antes do deploy da Metric View."""

from __future__ import annotations

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_b7_orders_metrics_deploy_chains_fx_sync_before_metric_view_sql():
    doc = yaml.safe_load((REPO_ROOT / "resources" / "orders_metrics_deploy.job.yml").read_text(encoding="utf-8"))
    job = doc["resources"]["jobs"]["orders_metrics_deploy"]
    tasks = {t["task_key"]: t for t in job["tasks"]}

    assert "deploy_orders_executive_metric_view" in tasks
    mv_task = tasks["deploy_orders_executive_metric_view"]
    deps = [d["task_key"] for d in (mv_task.get("depends_on") or [])]
    assert deps, "deploy_orders_executive_metric_view deve depender de uma task que cria/atualiza reference_fx antes da Metric View"

    fx_task_key = deps[0]
    assert fx_task_key in tasks, f"Dependência '{fx_task_key}' não encontrada nas tasks do job"
    fx_task = tasks[fx_task_key]
    py_file = (fx_task.get("spark_python_task") or {}).get("python_file", "")
    assert "bcb_ptax_sync.py" in py_file, f"Task predecessora deve executar bcb_ptax_sync.py: {fx_task}"
