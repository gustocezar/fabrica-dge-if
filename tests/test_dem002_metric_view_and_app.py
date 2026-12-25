"""Testes L1/L2 da DEM-002: Unity Catalog Metric View (YAML 1.1), paridade DAX↔SQL e Databricks App React."""

import json
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_parity():
    spec = spec_from_file_location(
        "metric_parity",
        REPO_ROOT / "src" / "databricks_factory" / "metrics" / "metric_parity.py",
    )
    mod = module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_uc_metric_view_yaml_and_dax_parity():
    parity = _load_parity()
    res = parity.run_parity_check(REPO_ROOT, tolerance_pct=0.01)
    assert res["passed"] is True
    assert str(res["metric_view_version"]) == "1.1"
    assert res["pbi_measures_count"] == 6
    assert res["uc_measures_count"] >= 6
    assert res["missing_in_uc"] == []
    assert res["max_diff_pct"] == 0.0
    assert res["comparisons_count"] == 30


def test_dabs_metrics_job_and_databricks_app_contract():
    job_path = REPO_ROOT / "resources" / "orders_metrics_deploy.job.yml"
    job = yaml.safe_load(job_path.read_text(encoding="utf-8"))
    jdef = job["resources"]["jobs"]["orders_metrics_deploy"]
    assert "development" not in jdef
    assert jdef["tags"]["cost_center"] == "CC-DATA-ANALYTICS"
    assert jdef["tasks"][0]["sql_task"]["file"]["path"].endswith("orders_executive.metric_view.sql")

    app_yaml = yaml.safe_load((REPO_ROOT / "apps" / "orders_bi_app" / "app.yaml").read_text(encoding="utf-8"))
    assert app_yaml["command"] == ["node", "server/index.mjs"]

    defs = json.loads((REPO_ROOT / "apps" / "orders_bi_app" / "config" / "metric-views" / "definitions.json").read_text(encoding="utf-8"))
    mv = defs["metricViews"]["orders_executive"]
    assert mv["executor"] == "user"
    assert mv["source"].count(".") == 2
