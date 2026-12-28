"""Item 9 (TDD): parametrização dev/hml/prod sem vazamento de orders_medallion_dev, warehouse_id obrigatório e volume exclusivo do Portal."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
RESOLVER_SCRIPT = REPO_ROOT / "scripts" / "resolve-target-config.py"


def test_portal_databricks_yml_uses_dedicated_volume_and_parametrized_targets():
    doc = yaml.safe_load((REPO_ROOT / "apps" / "factory_portal" / "databricks.yml").read_text(encoding="utf-8"))
    raw = (REPO_ROOT / "apps" / "factory_portal" / "databricks.yml").read_text(encoding="utf-8")

    # Estado do Portal nunca pode ficar dentro de raw_landing (lido como JSON pelo Auto Loader)
    assert "raw_landing/factory_state" not in raw, "Estado do Portal não pode ficar em raw_landing!"
    app = doc["resources"]["apps"]["factory_portal"]
    env_map = {e["name"]: e.get("value", "") for e in app["config"]["env"]}
    assert "raw_landing" not in env_map.get("FACTORY_STATE_DIR", ""), f"FACTORY_STATE_DIR ainda aponta para raw_landing: {env_map}"
    assert "${var.catalog}" in env_map.get("FACTORY_STATE_DIR", "")
    assert "${var.schema}" in env_map.get("FACTORY_STATE_DIR", "")
    assert "${var.portal_state_volume}" in env_map.get("FACTORY_STATE_DIR", "")

    vol_res = next(r for r in app["resources"] if r["name"] == "factory-state-volume")
    sec_name = vol_res["uc_securable"]["securable_full_name"]
    assert "raw_landing" not in sec_name and "orders_medallion_dev" not in sec_name
    assert sec_name == "${var.catalog}.${var.schema}.${var.portal_state_volume}"

    # hml e prod não podem inventar warehouse_id nem herdar default de dev
    assert not doc.get("variables", {}).get("warehouse_id", {}).get("default"), (
        "warehouse_id global não pode ter default de dev (vazaria para hml/prod)"
    )
    assert doc["targets"]["hml"]["variables"]["schema"] != "orders_medallion_dev"
    assert doc["targets"]["prod"]["variables"]["schema"] != "orders_medallion_dev"


def test_metric_view_sql_source_is_not_hardcoded_to_dev():
    sql = (REPO_ROOT / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql").read_text(encoding="utf-8")
    assert "orders_medallion_dev" not in sql, "orders_executive.metric_view.sql ainda contém source fixo de dev!"
    assert "${catalog}.${schema}.gold_orders_daily" in sql


def test_resolve_target_config_fails_without_warehouse_id_in_prod_and_has_zero_dev_leaks_when_provided(tmp_path: Path):
    assert RESOLVER_SCRIPT.exists(), "scripts/resolve-target-config.py não existe"

    # Sem warehouse_id em prod deve falhar com mensagem clara
    proc_fail = subprocess.run(
        [sys.executable, str(RESOLVER_SCRIPT), "--repo-root", str(REPO_ROOT), "--target", "prod"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_fail.returncode != 0, "prod sem warehouse_id deveria falhar!"
    assert "warehouse_id" in (proc_fail.stderr + proc_fail.stdout).lower()

    # Com warehouse_id explícito em prod deve resolver 100% sem nenhuma ocorrência de orders_medallion_dev
    render_dir = tmp_path / "prod_rendered"
    proc_ok = subprocess.run(
        [
            sys.executable, str(RESOLVER_SCRIPT),
            "--repo-root", str(REPO_ROOT),
            "--target", "prod",
            "--warehouse-id", "wh-prod-explicit-id",
            "--alert-email", "alerts@corp-platform.internal",
            "--render-dir", str(render_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_ok.returncode == 0, f"Falhou ao resolver prod: {proc_ok.stderr}\n{proc_ok.stdout}"
    resolved = json.loads(proc_ok.stdout)
    assert resolved["catalog"] == "prod_analytics"
    assert resolved["schema"] == "orders_medallion"
    assert resolved["warehouse_id"] == "wh-prod-explicit-id"
    assert "orders_medallion_dev" not in json.dumps(resolved)
    assert "raw_landing" not in resolved["portal_state_dir"]

    # Todos os artefatos renderizados para prod devem estar 100% livres de orders_medallion_dev
    rendered_files = list(render_dir.rglob("*"))
    assert any(p.name == "orders_executive.metric_view.sql" for p in rendered_files)
    assert any(p.name == "definitions.json" for p in rendered_files)
    assert any(p.name == "orders_ontology.yaml" for p in rendered_files)
    for f in rendered_files:
        if f.is_file():
            txt = f.read_text(encoding="utf-8")
            assert "orders_medallion_dev" not in txt, f"Vazamento de dev em {f.name} para prod!"
            assert "prod_analytics.orders_medallion" in txt
