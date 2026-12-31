"""TDD tests for DEM-017: Data Show Netflix-style Finance & Insurance Showcase (Python + React)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from databricks_factory.powerbi.data_show import (
    DATA_SHOW_CATALOG,
    list_data_show_templates,
    route_agentic_intent,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
BI_APP_DIR = REPO_ROOT / "apps" / "orders_bi_app"


def test_data_show_python_catalog_has_6_finance_insurance_templates_and_filters():
    assert len(DATA_SHOW_CATALOG) == 6
    expected_ids = {
        "c-level-boardroom",
        "finance-pl-waterfall",
        "insurance-underwriting-funnel",
        "operational-command-center",
        "agentic-financial-copilot",
        "audit-lineage-inspector",
    }
    assert set(DATA_SHOW_CATALOG.keys()) == expected_ids

    seguros = list_data_show_templates(category="Seguros & Atuarial")
    assert len(seguros) == 1
    assert seguros[0]["id"] == "insurance-underwriting-funnel"

    simples = list_data_show_templates(complexity="Simples")
    assert len(simples) == 1
    assert simples[0]["id"] == "c-level-boardroom"


def test_data_show_agentic_router_selects_matching_financial_and_insurance_lenses():
    r_pl = route_agentic_intent("Quero ver a ponte P&L de descontos e receita líquida")
    assert r_pl["template_id"] == "finance-pl-waterfall"
    assert r_pl["confidence"] == "high"

    r_ins = route_agentic_intent("Mostre o funil de subscrição, seguros e radar de risco por carteira")
    assert r_ins["template_id"] == "insurance-underwriting-funnel"

    r_ops = route_agentic_intent("Analise outliers operacionais de ticket médio e volume")
    assert r_ops["template_id"] == "operational-command-center"

    r_aud = route_agentic_intent("Preciso auditar a linhagem DAX e o SQL governado")
    assert r_aud["template_id"] == "audit-lineage-inspector"

    r_exec = route_agentic_intent("Resumo executivo C-Level para diretoria")
    assert r_exec["template_id"] == "c-level-boardroom"


def test_data_show_registered_in_pbi_universal_engine_preserving_legacy_templates():
    script = REPO_ROOT / "scripts" / "pbi-universal-engine.py"
    spec = importlib.util.spec_from_file_location("pbi_univ_datashow", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    cat = mod.WEB_TEMPLATES_CATALOG
    for legacy_id in ("mirror", "executive-clean", "operational-drilldown", "dark-databricks"):
        assert legacy_id in cat, f"Template legado {legacy_id} não pode ser removido"
    for ds_id in DATA_SHOW_CATALOG:
        assert ds_id in cat, f"Template Data Show {ds_id} deve estar registrado em WEB_TEMPLATES_CATALOG"


def test_data_show_react_module_uses_framer_motion_and_5_institutional_echarts():
    pkg = json.loads((BI_APP_DIR / "package.json").read_text(encoding="utf-8"))
    deps = pkg.get("dependencies", {})
    assert "framer-motion" in deps, "apps/orders_bi_app/package.json deve incluir framer-motion"
    assert "echarts" in deps
    assert "@tanstack/react-table" in deps

    catalog_ts = (BI_APP_DIR / "src" / "components" / "datashow" / "dataShowCatalog.ts").read_text(encoding="utf-8")
    gallery_tsx = (BI_APP_DIR / "src" / "components" / "datashow" / "DataShowGallery.tsx").read_text(encoding="utf-8")
    charts_tsx = (BI_APP_DIR / "src" / "components" / "datashow" / "FinanceInsuranceCharts.tsx").read_text(encoding="utf-8")
    app_tsx = (BI_APP_DIR / "src" / "App.tsx").read_text(encoding="utf-8")

    assert "Data Show" in gallery_tsx
    assert "framer-motion" in gallery_tsx
    assert "resolveAgenticDataShow" in catalog_ts
    assert "computeFinancialInsights" in catalog_ts

    for chart_fn in (
        "FinanceWaterfallChart",
        "MarginGaugeChart",
        "InsuranceFunnelChart",
        "InsuranceRadarChart",
        "OperationalScatterChart",
    ):
        assert chart_fn in charts_tsx, f"FinanceInsuranceCharts.tsx deve exportar {chart_fn}"

    assert "DataShowGallery" in app_tsx
    assert "AnimatePresence" in app_tsx
    assert "mixedCurrencies" in app_tsx
    assert "byCurrency" in app_tsx
    assert "(R$)" not in app_tsx
