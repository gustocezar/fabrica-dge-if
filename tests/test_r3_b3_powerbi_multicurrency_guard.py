"""Rodada 3 — B3 (TDD): Power BI (original, recriado e demo HTML) não pode somar BRL+USD+MXN nem formatar moeda nativa como 'R$'."""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
TMDL_ORIG = REPO_ROOT / "bi" / "orders_executive" / "OrdersExecutive.SemanticModel" / "definition" / "tables" / "gold_orders_daily.tmdl"
TMDL_REBUILT = REPO_ROOT / "bi" / "orders_executive_rebuilt" / "OrdersExecutiveRebuilt.SemanticModel" / "definition" / "tables" / "gold_orders_daily.tmdl"
HTML_DEMO = REPO_ROOT / "docs" / "architecture" / "pbi-rebuilt-fake-demo.html"


def _load_pbi_reg():
    spec = importlib.util.spec_from_file_location("pbi_reg_b3", REPO_ROOT / "scripts" / "pbi-regression.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_b3_powerbi_tmdl_blocks_mixed_currency_sum_and_removes_brl_symbol_from_native_measures():
    reg = _load_pbi_reg()

    for label, proj_dir, tmdl_path in (
        ("orders_executive", REPO_ROOT / "bi" / "orders_executive", TMDL_ORIG),
        ("orders_executive_rebuilt", REPO_ROOT / "bi" / "orders_executive_rebuilt", TMDL_REBUILT),
    ):
        measures = reg._parse_tmdl_measures(proj_dir)
        # 1. Medidas em moeda nativa não podem usar formato fixo "R$"
        for mname in ("Gross Revenue", "Net Revenue", "Average Ticket", "Net Revenue YTD"):
            fmt = measures[mname]["formatString"]
            assert "R$" not in fmt, f"{label}::{mname} ainda formata moeda nativa com 'R$': {fmt}"

        # 2. Avaliar DAX em slice multi-moeda (ALL = BR+US+MX) DEVE retornar None (BLANK()), nunca somar moedas!
        net_all = reg._eval_dax_measure("Net Revenue", measures, reg.REFERENCE_ROWS)
        gross_all = reg._eval_dax_measure("Gross Revenue", measures, reg.REFERENCE_ROWS)
        assert net_all is None, f"{label}::Net Revenue somou moedas distintas em ALL: {net_all}"
        assert gross_all is None, f"{label}::Gross Revenue somou moedas distintas em ALL: {gross_all}"

        # 3. Em slice de moeda única (BR ou US), devolve o valor exato da moeda nativa
        br_rows = [r for r in reg.REFERENCE_ROWS if r["country_code"] == "BR"]
        us_rows = [r for r in reg.REFERENCE_ROWS if r["country_code"] == "US"]
        assert reg._eval_dax_measure("Net Revenue", measures, br_rows) == 868700.0
        assert reg._eval_dax_measure("Net Revenue", measures, us_rows) == 688200.0
        assert reg._eval_dax_measure("Completed Orders", measures, reg.REFERENCE_ROWS) == 4900.0


def test_b3_html_demo_does_not_sum_mixed_currencies_as_brl():
    html = HTML_DEMO.read_text(encoding="utf-8")
    # Não deve formatar Net Revenue multi-país diretamente com fmtBRL(net) sem bloquear moedas mistas
    assert "Bloqueado (moedas mistas)" in html or "mixedCurrencies" in html, (
        "pbi-rebuilt-fake-demo.html ainda soma moedas distintas sem bloqueio de moedas mistas"
    )
    assert "US$" in html and "MX$" in html, (
        "pbi-rebuilt-fake-demo.html deve formatar cada país na sua moeda nativa (R$, US$, MX$) e não sempre R$"
    )
