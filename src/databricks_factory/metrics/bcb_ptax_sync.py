"""Sincronização governada de taxas BCB PTAX -> BRL no Unity Catalog (`<catalog>.reference_fx.bcb_ptax_daily_rates`)."""

from __future__ import annotations

import argparse
import json
import math
import sys
import urllib.request
from datetime import date, timedelta
from typing import Any

DEFAULT_MAX_RATE_AGE_DAYS = 7
DEFAULT_LOOKBACK_DAYS = 730
MAX_DYNAMIC_LOOKBACK_DAYS = 3650  # 10 anos de histórico FX como teto seguro


def resolve_fx_lookback_days(
    *,
    default_lookback_days: int = DEFAULT_LOOKBACK_DAYS,
    min_foreign_order_date: date | str | None = None,
    reference_date: date | None = None,
    buffer_days: int = 7,
) -> int:
    """Expande dinamicamente o histórico FX a partir da menor order_date em moeda estrangeira (A4 Opção 1)."""
    if min_foreign_order_date is None:
        return default_lookback_days
    ref = reference_date or date.today()
    min_dt = (
        date.fromisoformat(str(min_foreign_order_date)[:10])
        if isinstance(min_foreign_order_date, str)
        else min_foreign_order_date
    )
    if min_dt >= ref:
        return default_lookback_days
    needed = (ref - min_dt).days + max(0, int(buffer_days))
    return min(MAX_DYNAMIC_LOOKBACK_DAYS, max(int(default_lookback_days), needed))


def _query_min_foreign_order_date(catalog: str, orders_schema: str) -> date | None:
    """Consulta no Spark a menor order_date válida em moeda estrangeira (USD/MXN) para expandir o histórico FX."""
    if not orders_schema.strip():
        return None
    cat = catalog.replace("`", "").replace("'", "")
    sch = orders_schema.replace("`", "").replace("'", "")
    try:
        from pyspark.sql import SparkSession  # type: ignore

        spark = SparkSession.builder.getOrCreate()
        for tbl in ("bronze_orders_raw", "silver_orders_clean"):
            try:
                row = spark.sql(
                    f"SELECT MIN(TRY_CAST(SUBSTRING(TRIM(CAST(order_date AS STRING)), 1, 10) AS DATE)) AS min_dt "
                    f"FROM `{cat}`.`{sch}`.`{tbl}` "
                    f"WHERE UPPER(TRIM(CAST(currency AS STRING))) IN ('USD', 'MXN')"
                ).first()
                if row is not None and row["min_dt"] is not None:
                    return date.fromisoformat(str(row["min_dt"])[:10])
            except Exception:  # noqa: BLE001, S112
                continue
    except Exception:  # noqa: BLE001
        return None
    return None


def _validate_positive_finite_rate(value: Any, label: str) -> float:
    num = float(value)
    if not math.isfinite(num) or num <= 0:
        raise RuntimeError(f"Taxa FX inválida (não finita ou <= 0) para {label}: {value!r}")
    return num


def fetch_bcb_ptax_usd_history(lookback_days: int = DEFAULT_LOOKBACK_DAYS) -> list[dict[str, Any]]:
    """Consulta a API Olinda oficial do Banco Central do Brasil (PTAX Fechamento) retornando série histórica diária USD -> BRL."""
    end = date.today()
    start = end - timedelta(days=lookback_days)
    url = (
        "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
        "CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
        f"?@moeda='USD'&@dataInicial='{start:%m-%d-%Y}'&@dataFinalCotacao='{end:%m-%d-%Y}'"
        "&$filter=tipoBoletim%20eq%20'Fechamento'&$orderby=dataHoraCotacao%20asc&$format=json"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "databricks-factory-fx/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    rows = payload.get("value") or []
    if not rows:
        raise RuntimeError("BCB PTAX Olinda API não retornou cotações históricas de fechamento para USD no período.")

    by_date: dict[str, dict[str, Any]] = {}
    for item in rows:
        dt = str(item["dataHoraCotacao"])[:10]
        by_date[dt] = {
            "rate_date": dt,
            "country_code": "US",
            "currency_code": "USD",
            "base_currency": "BRL",
            "buy_rate_to_brl": float(item["cotacaoCompra"]),
            "sell_rate_to_brl": float(item["cotacaoVenda"]),
            "rate_to_brl": float(item["cotacaoVenda"]),
            "source_name": "BCB_PTAX_OLINDA",
        }
    return [by_date[k] for k in sorted(by_date.keys())]


def fetch_bcb_ptax_usd(lookback_days: int = 120) -> dict[str, Any]:
    """Retorna a cotação de fechamento mais recente USD -> BRL a partir da série histórica BCB PTAX."""
    return fetch_bcb_ptax_usd_history(lookback_days=lookback_days)[-1]


def fetch_mxn_to_brl_history(lookback_days: int = DEFAULT_LOOKBACK_DAYS) -> list[dict[str, Any]]:
    """Consulta a série histórica diária MXN -> BRL via API Frankfurter (BCE). Fail-closed em indisponibilidade."""
    end = date.today()
    start = end - timedelta(days=lookback_days)
    url = f"https://api.frankfurter.app/{start:%Y-%m-%d}..{end:%Y-%m-%d}?from=MXN&to=BRL"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "databricks-factory-fx/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            fj = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError(f"API Frankfurter/BCE indisponível para série histórica MXN -> BRL: {exc}") from exc

    rates_map = fj.get("rates") or {}
    if not rates_map:
        raise RuntimeError("Frankfurter/BCE API não retornou série histórica para MXN -> BRL.")
    out: list[dict[str, Any]] = []
    for dt in sorted(rates_map.keys()):
        brl_val = _validate_positive_finite_rate(rates_map[dt]["BRL"], f"MXN@{dt}")
        out.append(
            {
                "rate_date": str(dt)[:10],
                "country_code": "MX",
                "currency_code": "MXN",
                "base_currency": "BRL",
                "buy_rate_to_brl": brl_val,
                "sell_rate_to_brl": brl_val,
                "rate_to_brl": brl_val,
                "source_name": "ECB_FRANKFURTER_CROSS_TO_BRL",
            }
        )
    return out


def fetch_mxn_to_brl_rate(fallback_date: str | None = None) -> dict[str, Any]:
    """Obtém a cotação mais recente MXN -> BRL via Frankfurter (BCE). Nunca inventa constante em caso de falha."""
    del fallback_date  # Mantido na assinatura apenas por compatibilidade; nunca substitui a data real da cotação.
    try:
        req = urllib.request.Request(
            "https://api.frankfurter.app/latest?from=MXN&to=BRL",
            headers={"User-Agent": "databricks-factory-fx/1.0"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            fj = json.loads(resp.read().decode("utf-8"))
        rate = _validate_positive_finite_rate(fj["rates"]["BRL"], "MXN@latest")
        rate_dt = str(fj["date"])[:10]
        date.fromisoformat(rate_dt)
        return {
            "rate_date": rate_dt,
            "country_code": "MX",
            "currency_code": "MXN",
            "base_currency": "BRL",
            "buy_rate_to_brl": rate,
            "sell_rate_to_brl": rate,
            "rate_to_brl": rate,
            "source_name": "ECB_FRANKFURTER_CROSS_TO_BRL",
        }
    except Exception as exc:
        raise RuntimeError(f"API Frankfurter/BCE indisponível para cotação MXN -> BRL: {exc}") from exc


def validate_fx_freshness(
    usd_rows: list[dict[str, Any]],
    mxn_rows: list[dict[str, Any]],
    *,
    reference_date: date | None = None,
    max_age_days: int = DEFAULT_MAX_RATE_AGE_DAYS,
) -> dict[str, Any]:
    """Valida que as cotações mais recentes de USD (BCB PTAX) e MXN (Frankfurter/BCE) não estão vencidas nem futuras."""
    ref = reference_date or date.today()
    summary: dict[str, Any] = {"reference_date": ref.isoformat(), "max_age_days": max_age_days, "currencies": {}}
    for ccy, rows in (("USD", usd_rows), ("MXN", mxn_rows)):
        if not rows:
            raise RuntimeError(f"Nenhuma cotação FX disponível para {ccy}.")
        latest = max(rows, key=lambda r: str(r["rate_date"])[:10])
        latest_dt_str = str(latest["rate_date"])[:10]
        latest_dt = date.fromisoformat(latest_dt_str)
        _validate_positive_finite_rate(latest["rate_to_brl"], f"{ccy}@{latest_dt_str}")
        age_days = (ref - latest_dt).days
        if age_days < 0:
            raise RuntimeError(
                f"Cotação FX de {ccy} com data futura ({latest_dt_str} > referência {ref.isoformat()})."
            )
        if age_days > max_age_days:
            raise RuntimeError(
                f"Cotação FX de {ccy} vencida: última data {latest_dt_str} (idade={age_days}d > max_age_days={max_age_days}d)."
            )
        summary["currencies"][ccy] = {
            "latest_rate_date": latest_dt_str,
            "age_days": age_days,
            "rate_to_brl": float(latest["rate_to_brl"]),
            "source_name": latest.get("source_name"),
        }
    return summary


def _as_row_list(rows_or_row: dict[str, Any] | list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [rows_or_row] if isinstance(rows_or_row, dict) else list(rows_or_row)


def build_fx_ddl_and_merge_sql(
    catalog: str,
    usd_rows: dict[str, Any] | list[dict[str, Any]],
    mxn_rows: dict[str, Any] | list[dict[str, Any]],
    *,
    batch_size: int = 200,
) -> list[str]:
    """Retorna statements SQL para manter `<catalog>.reference_fx.bcb_ptax_daily_rates` (histórico diário) e `bcb_ptax_latest_rates`.

    Usa cláusulas `VALUES (...)` em lotes limitados (`batch_size`) em vez de `UNION ALL`
    profundamente aninhado para evitar `java.lang.StackOverflowError` no parser Catalyst
    do Spark Connect Serverless em cargas de 730 dias (~1.000+ linhas).
    """
    if batch_size <= 0:
        raise ValueError(f"batch_size deve ser positivo: {batch_size}")
    cat = catalog.replace("`", "").replace("'", "")
    usd_list = _as_row_list(usd_rows)
    mxn_list = _as_row_list(mxn_rows)
    if not usd_list:
        raise ValueError("Lista de cotações USD vazia para geração do MERGE.")
    if not mxn_list:
        raise ValueError("Lista de cotações MXN vazia para geração do MERGE.")

    all_dates = sorted({str(r["rate_date"])[:10] for r in [*usd_list, *mxn_list]})
    value_tuples: list[str] = [
        f"    (DATE '{dt}', 'BR', 'BRL', 'BRL', "
        f"CAST(1.0 AS DOUBLE), CAST(1.0 AS DOUBLE), CAST(1.0 AS DOUBLE), "
        f"'NATIVE_BRL', current_timestamp())"
        for dt in all_dates
    ]

    for row in usd_list:
        ccy = str(row.get("currency_code") or "").upper()
        country = str(row.get("country_code") or "").upper()
        if ccy != "USD" or country != "US":
            raise ValueError(f"Linha inválida em usd_rows (esperado currency_code='USD', country_code='US'): {row!r}")
        dt = str(row["rate_date"])[:10]
        buy = _validate_positive_finite_rate(row["buy_rate_to_brl"], f"USD buy@{dt}")
        sell = _validate_positive_finite_rate(row["sell_rate_to_brl"], f"USD sell@{dt}")
        rate = _validate_positive_finite_rate(row["rate_to_brl"], f"USD rate@{dt}")
        src = str(row["source_name"]).replace("'", "")
        value_tuples.append(
            f"    (DATE '{dt}', 'US', 'USD', 'BRL', "
            f"CAST({buy} AS DOUBLE), CAST({sell} AS DOUBLE), CAST({rate} AS DOUBLE), "
            f"'{src}', current_timestamp())"
        )

    for row in mxn_list:
        ccy = str(row.get("currency_code") or "").upper()
        country = str(row.get("country_code") or "").upper()
        if ccy != "MXN" or country != "MX":
            raise ValueError(f"Linha inválida em mxn_rows (esperado currency_code='MXN', country_code='MX'): {row!r}")
        dt = str(row["rate_date"])[:10]
        buy = _validate_positive_finite_rate(row["buy_rate_to_brl"], f"MXN buy@{dt}")
        sell = _validate_positive_finite_rate(row["sell_rate_to_brl"], f"MXN sell@{dt}")
        rate = _validate_positive_finite_rate(row["rate_to_brl"], f"MXN rate@{dt}")
        src = str(row["source_name"]).replace("'", "")
        value_tuples.append(
            f"    (DATE '{dt}', 'MX', 'MXN', 'BRL', "
            f"CAST({buy} AS DOUBLE), CAST({sell} AS DOUBLE), CAST({rate} AS DOUBLE), "
            f"'{src}', current_timestamp())"
        )

    merge_stmts: list[str] = []
    for idx in range(0, len(value_tuples), batch_size):
        chunk = ",\n".join(value_tuples[idx : idx + batch_size])
        merge_stmts.append(
            f"""MERGE INTO `{cat}`.reference_fx.bcb_ptax_daily_rates AS t
USING (
  SELECT rate_date, country_code, currency_code, base_currency,
         buy_rate_to_brl, sell_rate_to_brl, rate_to_brl, source_name, ingested_at
  FROM VALUES
{chunk}
  AS v(rate_date, country_code, currency_code, base_currency,
       buy_rate_to_brl, sell_rate_to_brl, rate_to_brl, source_name, ingested_at)
) AS s
ON t.rate_date = s.rate_date AND t.currency_code = s.currency_code
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *"""
        )

    return [
        f"CREATE SCHEMA IF NOT EXISTS `{cat}`.reference_fx COMMENT 'Tabelas governadas de câmbio FX (BCB PTAX USD + Frankfurter/BCE MXN -> BRL)'",
        f"""CREATE TABLE IF NOT EXISTS `{cat}`.reference_fx.bcb_ptax_daily_rates (
  rate_date DATE NOT NULL,
  country_code STRING NOT NULL,
  currency_code STRING NOT NULL,
  base_currency STRING NOT NULL,
  buy_rate_to_brl DOUBLE NOT NULL,
  sell_rate_to_brl DOUBLE NOT NULL,
  rate_to_brl DOUBLE NOT NULL,
  source_name STRING NOT NULL,
  ingested_at TIMESTAMP NOT NULL
) USING DELTA
COMMENT 'Série histórica diária governada de conversão para BRL (Real) — BCB PTAX (USD) e Frankfurter/BCE (MXN)'""",
        *merge_stmts,
        f"""CREATE OR REPLACE VIEW `{cat}`.reference_fx.bcb_ptax_latest_rates AS
SELECT
  country_code,
  currency_code,
  base_currency,
  rate_date,
  buy_rate_to_brl,
  sell_rate_to_brl,
  rate_to_brl,
  source_name,
  ingested_at
FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY currency_code ORDER BY rate_date DESC, ingested_at DESC) AS rn
  FROM `{cat}`.reference_fx.bcb_ptax_daily_rates
)
WHERE rn = 1""",
    ]


def _load_cached_fx_rows(catalog: str) -> list[dict[str, Any]]:
    """Lê as cotações já gravadas em `<catalog>.reference_fx.bcb_ptax_daily_rates` via Spark para fallback degradado."""
    cat = catalog.replace("`", "").replace("'", "")
    try:
        from pyspark.sql import SparkSession  # type: ignore

        spark = SparkSession.builder.getOrCreate()
        rows = spark.sql(
            f"SELECT CAST(rate_date AS STRING) AS rate_date, country_code, currency_code, "
            f"CAST(rate_to_brl AS DOUBLE) AS rate_to_brl, source_name "
            f"FROM `{cat}`.reference_fx.bcb_ptax_daily_rates "
            f"WHERE UPPER(currency_code) IN ('USD', 'MXN')"
        ).collect()
        return [
            {
                "rate_date": str(r["rate_date"])[:10],
                "country_code": str(r["country_code"] or ""),
                "currency_code": str(r["currency_code"] or "").upper(),
                "rate_to_brl": float(r["rate_to_brl"]),
                "source_name": str(r["source_name"] or ""),
            }
            for r in rows
            if r["rate_date"] is not None and r["rate_to_brl"] is not None
        ]
    except Exception:  # noqa: BLE001
        return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Historical FX Sync (BCB PTAX USD + Frankfurter/BCE MXN -> BRL)")
    parser.add_argument("--catalog", default="main")
    parser.add_argument("--orders-schema", default="", help="Schema de pedidos para expansão dinâmica do histórico FX pela menor order_date em moeda estrangeira.")
    parser.add_argument("--mode", default="spark", choices=["spark", "dry-run"])
    parser.add_argument("--lookback-days", type=int, default=DEFAULT_LOOKBACK_DAYS)
    parser.add_argument("--max-rate-age-days", type=int, default=DEFAULT_MAX_RATE_AGE_DAYS)
    parser.add_argument(
        "--allow-cached-fallback",
        action="store_true",
        help="No orquestrador, permite seguir com aviso explícito se a API falhar mas já houver USD e MXN <= max-rate-age-days na tabela.",
    )
    args = parser.parse_args(argv)

    min_foreign_dt = (
        _query_min_foreign_order_date(args.catalog, args.orders_schema)
        if args.mode == "spark" and args.orders_schema
        else None
    )
    effective_lookback = resolve_fx_lookback_days(
        default_lookback_days=args.lookback_days,
        min_foreign_order_date=min_foreign_dt,
    )

    try:
        usd_rows = fetch_bcb_ptax_usd_history(lookback_days=effective_lookback)
        mxn_rows = fetch_mxn_to_brl_history(lookback_days=effective_lookback)
        freshness = validate_fx_freshness(usd_rows, mxn_rows, max_age_days=args.max_rate_age_days)
        stmts = build_fx_ddl_and_merge_sql(args.catalog, usd_rows, mxn_rows)
    except (RuntimeError, ValueError, OSError) as exc:
        if args.allow_cached_fallback:
            cached = _load_cached_fx_rows(args.catalog)
            cached_usd = [r for r in cached if str(r.get("currency_code") or "").upper() == "USD"]
            cached_mxn = [r for r in cached if str(r.get("currency_code") or "").upper() == "MXN"]
            try:
                cached_freshness = validate_fx_freshness(
                    cached_usd, cached_mxn, max_age_days=args.max_rate_age_days
                )
            except (RuntimeError, ValueError, OSError) as cache_exc:
                print(
                    json.dumps(
                        {
                            "ok": False,
                            "degraded_fallback": False,
                            "mode": args.mode,
                            "catalog": args.catalog,
                            "max_rate_age_days": args.max_rate_age_days,
                            "error": f"API FX falhou ({exc}) e cache não atende frescor <= {args.max_rate_age_days}d ({cache_exc})",
                        },
                        indent=2,
                        ensure_ascii=False,
                    )
                )
                return 1
            print(
                json.dumps(
                    {
                        "ok": True,
                        "degraded_fallback": True,
                        "mode": args.mode,
                        "catalog": args.catalog,
                        "table": f"{args.catalog}.reference_fx.bcb_ptax_daily_rates",
                        "warning": (
                            f"API FX indisponível ({exc}); seguindo em modo degradado com cotações USD/MXN "
                            f"já gravadas com idade <= {args.max_rate_age_days}d."
                        ),
                        "freshness": cached_freshness,
                    },
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return 0
        print(
            json.dumps(
                {
                    "ok": False,
                    "degraded_fallback": False,
                    "mode": args.mode,
                    "catalog": args.catalog,
                    "max_rate_age_days": args.max_rate_age_days,
                    "error": str(exc),
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 1

    if args.mode == "spark":
        from pyspark.sql import SparkSession  # type: ignore

        spark = SparkSession.builder.getOrCreate()
        for stmt in stmts:
            spark.sql(stmt)

    print(
        json.dumps(
            {
                "ok": True,
                "mode": args.mode,
                "catalog": args.catalog,
                "table": f"{args.catalog}.reference_fx.bcb_ptax_daily_rates",
                "latest_view": f"{args.catalog}.reference_fx.bcb_ptax_latest_rates",
                "freshness": freshness,
                "effective_lookback_days": effective_lookback,
                "min_foreign_order_date": min_foreign_dt.isoformat() if min_foreign_dt else None,
                "usd_history_rows": len(usd_rows),
                "mxn_history_rows": len(mxn_rows),
                "latest_rates": [
                    {"country_code": "BR", "currency_code": "BRL", "rate_to_brl": 1.0, "source_name": "NATIVE_BRL"},
                    usd_rows[-1],
                    mxn_rows[-1],
                ],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    _rc = main(sys.argv[1:])
    if _rc != 0:
        raise SystemExit(_rc)
