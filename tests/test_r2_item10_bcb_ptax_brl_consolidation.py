"""Item 10 + B5 (TDD): tabela BCB PTAX no UC, join FX BRL na Metric View, consolidado BRL nos apps e DABs sem profile fixo."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
PORTAL_SERVER = REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs"
BI_SERVER = REPO_ROOT / "apps" / "orders_bi_app" / "server" / "index.mjs"
PORTAL_HTML = REPO_ROOT / "apps" / "factory_portal" / "public" / "index.html"
BI_TSX = REPO_ROOT / "apps" / "orders_bi_app" / "src" / "App.tsx"


def _eval_node(js: str) -> dict:
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", js],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def test_bcb_ptax_sync_job_and_metric_view_brl_fx_join_exist():
    sync_py = REPO_ROOT / "src" / "databricks_factory" / "metrics" / "bcb_ptax_sync.py"
    assert sync_py.exists(), "src/databricks_factory/metrics/bcb_ptax_sync.py deve existir"

    job_yml = REPO_ROOT / "resources" / "orders_fx_ptax_sync.job.yml"
    assert job_yml.exists(), "resources/orders_fx_ptax_sync.job.yml deve existir"
    doc = yaml.safe_load(job_yml.read_text(encoding="utf-8"))
    job = next(iter(doc["resources"]["jobs"].values()))
    assert job.get("schedule"), "Job de sync BCB PTAX deve ter schedule"
    assert set(job.get("tags", {}).keys()) >= {"cost_center", "project", "owner", "environment"}

    mv_sql = (REPO_ROOT / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql").read_text(encoding="utf-8")
    assert "dim_fx_ptax" in mv_sql and "bcb_ptax_daily_rates" in mv_sql, (
        "orders_executive.metric_view.sql deve fazer join histórico com dim_fx_ptax (bcb_ptax_daily_rates)"
    )
    for measure in ("Gross Revenue (BRL)", "Net Revenue (BRL)", "Discount Amount (BRL)", "Average Ticket (BRL)"):
        assert measure in mv_sql, f"Medida consolidada em BRL ausente na Metric View: {measure}"


def test_apps_expose_consolidated_brl_alongside_native_currencies_without_raw_mixed_sum():
    for server_path in (PORTAL_SERVER, BI_SERVER):
        out = _eval_node(
            f"import {{ queryLocalParityMetricView }} from {json.dumps(server_path.as_uri())};"
            "console.log(JSON.stringify(queryLocalParityMetricView('ALL', 'ALL')));"
        )
        # Garantia A6 preservada: summary nativo continua null em moedas mistas
        assert out["mixedCurrencies"] is True
        assert out["summary"]["netRevenue"] is None

        # Novo consolidado governado em BRL via BCB PTAX
        cbrl = out.get("consolidatedBrl")
        assert isinstance(cbrl, dict), f"{server_path.name} deve devolver consolidatedBrl"
        assert cbrl["currency"] == "BRL"
        assert "bcb_ptax" in str(cbrl.get("fxSource", "")).lower()
        # BRL(868700*1.0) + USD(688200*5.0) + MXN(169100*0.29) = 868700 + 3441000 + 49039 = 4358739.0
        assert abs(cbrl["netRevenue"] - 4358739.0) < 1.0, f"Conversão BRL inesperada: {cbrl}"
        assert cbrl["grossRevenue"] > cbrl["netRevenue"]

    assert "consolidatedBrl" in BI_TSX.read_text(encoding="utf-8")
    assert "consolidatedBrl" in PORTAL_HTML.read_text(encoding="utf-8")


def test_databricks_yml_has_no_hardcoded_local_profile_so_ci_oauth_m2m_validates():
    bundle = yaml.safe_load((REPO_ROOT / "databricks.yml").read_text(encoding="utf-8"))
    for tname, tdef in (bundle.get("targets") or {}).items():
        ws = (tdef or {}).get("workspace") or {}
        assert "profile" not in ws, (
            f"databricks.yml target '{tname}' não deve fixar workspace.profile (quebra OAuth M2M no CI)"
        )
