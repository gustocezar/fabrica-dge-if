"""Rodada 2 — A6 (TDD): nenhuma API ou tela pode somar BRL + USD + MXN sem conversão cambial."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PORTAL_SERVER = REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs"
BI_APP_SERVER = REPO_ROOT / "apps" / "orders_bi_app" / "server" / "index.mjs"
BI_APP_TSX = REPO_ROOT / "apps" / "orders_bi_app" / "src" / "App.tsx"
PORTAL_HTML = REPO_ROOT / "apps" / "factory_portal" / "public" / "index.html"


def _eval_node(js: str) -> dict:
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", js],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def test_apis_never_return_mixed_currency_monetary_totals_and_group_by_currency():
    for server_path in (PORTAL_SERVER, BI_APP_SERVER):
        out = _eval_node(
            f"import {{ queryLocalParityMetricView }} from {json.dumps(server_path.as_uri())};"
            "console.log(JSON.stringify({"
            "  all: queryLocalParityMetricView('ALL', 'ALL'),"
            "  br: queryLocalParityMetricView('BR', '2026'),"
            "}));"
        )
        r_all = out["all"]
        assert r_all.get("mixedCurrencies") is True, f"{server_path.name}: ALL deve sinalizar mixedCurrencies=True"
        assert sorted(r_all.get("currenciesPresent") or []) == ["BRL", "MXN", "USD"]
        # Nenhum total monetário consolidado entre moedas diferentes sem conversão FX
        for field in ("grossRevenue", "netRevenue", "averageTicket", "netMarginPct", "netRevenueYtd"):
            assert r_all["summary"][field] is None, (
                f"{server_path.name}: summary.{field} somou moedas distintas sem conversão: {r_all['summary'][field]}"
            )
        # Deve devolver totais separados por moeda (byCurrency)
        by_ccy = {item["currency"]: item for item in (r_all.get("byCurrency") or [])}
        assert set(by_ccy.keys()) == {"BRL", "USD", "MXN"}
        assert by_ccy["BRL"]["netRevenue"] == 868700
        assert by_ccy["USD"]["netRevenue"] == 688200
        assert by_ccy["MXN"]["netRevenue"] == 169100

        # Filtro de moeda única (BR = BRL) continua retornando summary completo com currency='BRL'
        r_br = out["br"]
        assert r_br.get("mixedCurrencies") is False
        assert r_br["summary"]["currency"] == "BRL"
        assert r_br["summary"]["netRevenue"] == 486000


def test_ui_apps_format_by_currency_and_never_hardcode_brl_symbol_for_all_countries():
    tsx = BI_APP_TSX.read_text(encoding="utf-8")
    assert "mixedCurrencies" in tsx, "orders_bi_app/src/App.tsx deve tratar mixedCurrencies exibindo por moeda"
    assert "byCurrency" in tsx, "orders_bi_app/src/App.tsx deve exibir KPIs por moeda (byCurrency)"
    assert "(R$)" not in tsx, "orders_bi_app/src/App.tsx não deve rotular gráfico multi-país fixo como '(R$)'"

    html = PORTAL_HTML.read_text(encoding="utf-8")
    assert "mixedCurrencies" in html, "factory_portal/public/index.html deve tratar mixedCurrencies exibindo por moeda"
    assert "byCurrency" in html, "factory_portal/public/index.html deve exibir KPIs por moeda (byCurrency)"
