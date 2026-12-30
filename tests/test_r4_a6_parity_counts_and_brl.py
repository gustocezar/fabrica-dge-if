"""Rodada 4 — A6 (TDD):
- bi-e2e-reconciliation.py conta apenas comparações efetivamente executadas (não soma puladas pelo bloqueio B3);
- Reporta skipped_comparisons_count separadamente;
- Inclui as 4 medidas em BRL na paridade (Gross/Net/Discount/Average Ticket (BRL));
- Portal UI exibe puladas separadamente sem fabricar contagens.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
RECON_SCRIPT = REPO_ROOT / "scripts" / "bi-e2e-reconciliation.py"
PORTAL_HTML = REPO_ROOT / "apps" / "factory_portal" / "public" / "index.html"

EXPECTED_BRL_MEASURES = {
    "Gross Revenue (BRL)",
    "Net Revenue (BRL)",
    "Discount Amount (BRL)",
    "Average Ticket (BRL)",
}


def _load_recon():
    spec = importlib.util.spec_from_file_location("bi_e2e_reconciliation_r4", RECON_SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a6_reconciliation_excludes_skipped_comparisons_and_reports_them_separately():
    mod = _load_recon()
    res = mod.run_four_way_reconciliation(REPO_ROOT)
    assert res["ok"] is True, res
    assert "skipped_comparisons_count" in res, "Relatório deve expor skipped_comparisons_count separadamente"
    assert res["skipped_comparisons_count"] > 0, (
        "Fatias multimoneda (ALL e 2026) pulam medidas monetárias nativas no Power BI — skipped_comparisons_count deve ser > 0"
    )
    # Sem somar puladas + incluindo 4 medidas BRL, total_comparisons deve bater com a contagem independente
    assert res["skipped_comparisons_count"] == 16, (
        f"Esperadas 16 comparações puladas (2 fatias multimoneda x 8 medidas monetárias nativas), obtido: {res['skipped_comparisons_count']}"
    )
    indep_spec = importlib.util.spec_from_file_location(
        "test_r5_a5_indep", REPO_ROOT / "tests" / "test_r5_a5_parity_independent_count.py"
    )
    assert indep_spec and indep_spec.loader
    indep_mod = importlib.util.module_from_spec(indep_spec)
    indep_spec.loader.exec_module(indep_mod)
    indep_mod.assert_independent_parity_counts(res, REPO_ROOT)


def test_a6_reconciliation_includes_all_four_brl_measures():
    mod = _load_recon()
    res = mod.run_four_way_reconciliation(REPO_ROOT)
    assert res["ok"] is True, res
    verified = set(res.get("brl_measures_verified") or [])
    assert EXPECTED_BRL_MEASURES.issubset(verified), (
        f"Todas as 4 medidas BRL devem entrar na paridade: faltando {EXPECTED_BRL_MEASURES - verified}"
    )
    assert int(res.get("brl_comparisons_count", 0)) >= 20, (
        f"Esperadas >= 20 comparações das 4 medidas BRL (5 fatias x 4 medidas), obtido: {res.get('brl_comparisons_count')}"
    )


def test_a6_portal_ui_renders_skipped_comparisons_separately():
    html = PORTAL_HTML.read_text(encoding="utf-8")
    assert "skipped_comparisons_count" in html, (
        "Portal index.html deve ler e exibir skipped_comparisons_count separadamente"
    )
