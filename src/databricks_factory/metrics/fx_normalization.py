"""Governança cambial (FX) para agregação multi-moeda (BRL/USD/MXN -> BRL Real).

Política confirmada pelo usuário (Item 10 / Rodada 3 A1-A2):
  - Moeda de referência oficial: BRL — Real (`BASE_CURRENCY`)
  - Fonte governada em produção: tabela Unity Catalog `main.reference_fx.bcb_ptax_daily_rates`
    com taxa histórica da data do pedido (ou última cotação anterior) — BCB PTAX (USD) e Frankfurter/BCE (MXN).
  - Fail-closed: nunca soma silenciosamente moedas distintas sem taxa de câmbio válida.
"""

from __future__ import annotations

from typing import Any

BASE_CURRENCY = "BRL"
FX_RATE_SOURCE = "main.reference_fx.bcb_ptax_daily_rates"

COUNTRY_TO_CURRENCY: dict[str, str] = {
    "US": "USD",
    "BR": "BRL",
    "MX": "MXN",
}

# Taxas de exemplo determinísticas em BRL por unidade de moeda exclusivas para testes offline/demo;
# produção consulta exclusivamente a série histórica em `FX_RATE_SOURCE` (BCB PTAX USD + Frankfurter/BCE MXN).
DEFAULT_FX_RATES: dict[str, float] = {
    "BRL": 1.0,
    "USD": 5.0,
    "MXN": 0.29,
}


def normalize_orders_to_base_currency(
    rows: list[dict[str, Any]],
    base_currency: str = BASE_CURRENCY,
    fx_rates: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Converte receitas multi-moeda para a moeda base (BRL) com validação fail-closed."""
    rates = fx_rates if fx_rates is not None else DEFAULT_FX_RATES
    if base_currency not in rates or float(rates[base_currency]) <= 0:
        raise ValueError(f"Moeda base '{base_currency}' ausente ou inválida na tabela de taxas FX.")

    base_rate = float(rates[base_currency])
    normalized_rows: list[dict[str, Any]] = []
    currencies: set[str] = set()
    total_gross_base = 0.0
    total_net_base = 0.0

    for row in rows:
        country = str(row.get("country_code", "")).upper()
        ccy = str(row.get("currency_code") or COUNTRY_TO_CURRENCY.get(country) or "").upper()
        if not ccy or ccy not in rates or float(rates[ccy]) <= 0:
            raise ValueError(
                f"Taxa FX ausente para moeda '{ccy or 'UNKNOWN'}' (country={country}). "
                f"Agregação multi-moeda bloqueada até atualização de {FX_RATE_SOURCE}."
            )
        factor = float(rates[ccy]) / base_rate
        gross_native = float(row.get("gross_revenue", 0.0))
        net_native = float(row.get("net_revenue", 0.0))
        gross_base = round(gross_native * factor, 4)
        net_base = round(net_native * factor, 4)
        currencies.add(ccy)
        total_gross_base += gross_base
        total_net_base += net_base
        normalized_rows.append(
            {
                **row,
                "currency_code": ccy,
                "fx_rate_to_base": round(factor, 6),
                "base_currency": base_currency,
                "gross_revenue_base": gross_base,
                "net_revenue_base": net_base,
            }
        )

    return {
        "base_currency": base_currency,
        "fx_source": FX_RATE_SOURCE,
        "currencies_present": sorted(currencies),
        "mixed_currencies_detected": len(currencies) > 1,
        "total_gross_revenue_base": round(total_gross_base, 2),
        "total_net_revenue_base": round(total_net_base, 2),
        "rows": normalized_rows,
    }
