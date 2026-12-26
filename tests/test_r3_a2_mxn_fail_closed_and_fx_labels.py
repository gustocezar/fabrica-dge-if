"""Rodada 3 — A2 (TDD): falha na API MXN nunca grava constante 0.29, valida idade máxima da taxa e rotula BCB PTAX (USD) + Frankfurter/BCE (MXN)."""

from __future__ import annotations

import json
import urllib.error
from datetime import date
from pathlib import Path

import pytest

from databricks_factory.metrics import bcb_ptax_sync

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_a2_mxn_api_outage_fails_closed_without_inventing_029(monkeypatch, capsys):
    """Com Frankfurter fora do ar, fetch_mxn_to_brl_rate e main() devem falhar sem jamais gerar 0.29."""
    def _boom(*args, **kwargs):
        raise urllib.error.URLError("simulated Frankfurter outage")

    monkeypatch.setattr(bcb_ptax_sync.urllib.request, "urlopen", _boom)

    with pytest.raises(RuntimeError):
        bcb_ptax_sync.fetch_mxn_to_brl_rate("2026-12-20")

    # Simula USD respondendo ok e MXN fora do ar no CLI main(--mode dry-run)
    monkeypatch.setattr(
        bcb_ptax_sync,
        "fetch_bcb_ptax_usd_history",
        lambda lookback_days=365: [
            {
                "rate_date": "2026-12-26",
                "country_code": "US",
                "currency_code": "USD",
                "base_currency": "BRL",
                "buy_rate_to_brl": 5.60,
                "sell_rate_to_brl": 5.61,
                "rate_to_brl": 5.61,
                "source_name": "BCB_PTAX_OLINDA",
            }
        ],
    )
    rc = bcb_ptax_sync.main(["--catalog", "main", "--mode", "dry-run"])
    out = capsys.readouterr().out
    assert rc != 0, f"main() deveria falhar quando a API MXN está fora do ar, mas retornou {rc}"
    assert "0.29" not in out, f"Constante 0.29 vazou na saída: {out}"
    payload = json.loads(out)
    assert payload.get("ok") is False
    assert "MXN" in str(payload.get("error", "")).upper() or "FRANKFURTER" in str(payload.get("error", "")).upper()


def test_a2_stale_fx_rate_exceeding_max_age_days_is_rejected(monkeypatch, capsys):
    """Cotação mais recente acima da idade máxima configurada (ex.: 15 dias > max 7 dias) deve reprovar."""
    assert callable(getattr(bcb_ptax_sync, "validate_fx_freshness", None)), (
        "bcb_ptax_sync deve expor validate_fx_freshness com idade máxima configurável"
    )
    stale_usd = [
        {
            "rate_date": "2026-12-01",
            "country_code": "US",
            "currency_code": "USD",
            "base_currency": "BRL",
            "buy_rate_to_brl": 5.60,
            "sell_rate_to_brl": 5.61,
            "rate_to_brl": 5.61,
            "source_name": "BCB_PTAX_OLINDA",
        }
    ]
    fresh_mxn = [
        {
            "rate_date": "2026-12-25",
            "country_code": "MX",
            "currency_code": "MXN",
            "base_currency": "BRL",
            "buy_rate_to_brl": 0.28,
            "sell_rate_to_brl": 0.28,
            "rate_to_brl": 0.28,
            "source_name": "ECB_FRANKFURTER_CROSS_TO_BRL",
        }
    ]
    with pytest.raises(RuntimeError, match="USD|idade|vencid|stale|age"):
        bcb_ptax_sync.validate_fx_freshness(
            stale_usd, fresh_mxn, reference_date=date(2026, 12, 26), max_age_days=7
        )


def test_a2_fx_labels_disclose_both_bcb_ptax_usd_and_frankfurter_bce_mxn():
    """Metric View, ontologia e telas devem informar que USD vem do BCB PTAX e MXN vem do Frankfurter/BCE."""
    targets = [
        REPO_ROOT / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql",
        REPO_ROOT / "ontology" / "orders_ontology.yaml",
        REPO_ROOT / "apps" / "orders_bi_app" / "src" / "App.tsx",
        REPO_ROOT / "apps" / "factory_portal" / "public" / "index.html",
        REPO_ROOT / "apps" / "orders_bi_app" / "server" / "index.mjs",
        REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs",
    ]
    for path in targets:
        txt = path.read_text(encoding="utf-8")
        assert "Frankfurter" in txt or "BCE" in txt, (
            f"{path.relative_to(REPO_ROOT)} cita BCB PTAX sem identificar Frankfurter/BCE para MXN"
        )
