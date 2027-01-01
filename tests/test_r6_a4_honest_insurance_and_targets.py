"""TDD tests for Rodada 6 A4: No retail-as-insurance labels, no invented minimums/defaults, no duplicate radar metric, no hardcoded 88% target."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DS_DIR = REPO_ROOT / "apps" / "orders_bi_app" / "src" / "components" / "datashow"
CHARTS_TSX = DS_DIR / "FinanceInsuranceCharts.tsx"
CATALOG_TS = DS_DIR / "dataShowCatalog.ts"
GALLERY_TSX = DS_DIR / "DataShowGallery.tsx"
APP_TSX = REPO_ROOT / "apps" / "orders_bi_app" / "src" / "App.tsx"


def test_r6_a4_no_retail_orders_labeled_as_insurance_in_orders_bi_app() -> None:
    combined = "\n".join(
        p.read_text(encoding="utf-8") for p in (CHARTS_TSX, CATALOG_TS, GALLERY_TSX, APP_TSX)
    )
    forbidden_terms = [
        "Prêmio Bruto Subscrito",
        "Prêmio Líquido Retido",
        "Radar Atuarial",
        "emissões concluídas",
        "Emissões concluídas",
        "Carteira Segurada",
        "insurance-underwriting-funnel",
    ]
    found = [term for term in forbidden_terms if term in combined]
    assert not found, f"Tela de pedidos não pode rotular pedidos como seguros: encontrados {found}"


def test_r6_a4_no_invented_minimums_defaults_or_duplicate_radar_metric() -> None:
    charts = CHARTS_TSX.read_text(encoding="utf-8")
    assert "Math.max(12" not in charts, "Altura mínima inventada Math.max(12, ...) proibida"
    assert "Math.max(8" not in charts, "Altura mínima inventada Math.max(8, ...) proibida"
    assert "* 0.82" not in charts, "Fator inventado * 0.82 proibido"
    assert ": 0.88" not in charts, "Fallback inventado 0.88 proibido"
    assert "Retenção Pós-Desc." not in charts, "Métrica duplicada no radar (líquida / bruta = margem) proibida"


def test_r6_a4_no_hardcoded_88_target_without_config_and_null_margin_shows_sem_dado() -> None:
    charts = CHARTS_TSX.read_text(encoding="utf-8")
    catalog = CATALOG_TS.read_text(encoding="utf-8")
    app = APP_TSX.read_text(encoding="utf-8")

    assert "targetPct = 88" not in charts, "Meta fixa 88% sem origem proibida em MarginGaugeChart"
    assert "targetPct={88}" not in app, "Meta fixa 88% sem origem proibida em App.tsx"
    assert "Meta 88%" not in catalog and "88,0%" not in catalog, "Meta fixa 88% proibida em dataShowCatalog.ts"
    assert "Sem dado" in charts or "sem dado" in charts.lower(), (
        "MarginGaugeChart deve mostrar 'sem dado' quando a margem for nula/desconhecida"
    )
    # Gauge must NOT fall back to numeric 0 when marginPct is null
    gauge_section = charts.split("export function MarginGaugeChart", 1)[1].split("export function ", 1)[0]
    assert "pctValue == null" in gauge_section and "Sem dado" in gauge_section
    assert ": 0;" not in gauge_section, "MarginGaugeChart não deve mostrar 0% quando a margem é desconhecida"


def test_r6_a4_behavioral_insights_never_cite_unsourced_88_target_or_emissoes() -> None:
    """Executes compiled TypeScript logic via Node to verify computeFinancialInsights output."""
    script = f"""
import {{ computeFinancialInsights, DATA_SHOW_MODELS }} from '{CATALOG_TS.as_posix()}';
const insights = computeFinancialInsights({{
  periodLabel: '2026',
  mixedCurrencies: false,
  summary: {{
    currency: 'BRL',
    grossRevenue: 1000,
    netRevenue: 850,
    completedOrders: 10,
    averageTicket: 85,
    netMarginPct: 0.85,
  }},
  byCountry: [
    {{ country: 'BR', currency: 'BRL', gross: 1000, net: 850, orders: 10, avgTicket: 85, marginPct: 0.85 }},
  ],
  parity: null,
}});
console.log(JSON.stringify({{ modelIds: DATA_SHOW_MODELS.map(m => m.id), insights }}));
"""
    proc = subprocess.run(
        ["node", "--experimental-strip-types", "-e", script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Falha ao executar dataShowCatalog.ts via Node: {proc.stderr}"
    payload = json.loads(proc.stdout)
    assert "insurance-underwriting-funnel" not in payload["modelIds"]
    serialized = json.dumps(payload["insights"], ensure_ascii=False).lower()
    assert "88" not in serialized, f"Insight não pode citar meta 88% fixa: {serialized}"
    assert "emiss" not in serialized, f"Insight de pedidos não pode chamar pedidos de 'emissões': {serialized}"
