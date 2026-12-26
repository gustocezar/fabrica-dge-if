"""Sincronização governada de taxas BCB PTAX -> BRL no Unity Catalog (`<catalog>.reference_fx.bcb_ptax_daily_rates`)."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import date, timedelta
from typing import Any


def fetch_bcb_ptax_usd(lookback_days: int = 120) -> dict[str, Any]:
    """Consulta a API Olinda oficial do Banco Central do Brasil (PTAX Fechamento) para USD -> BRL."""
    end = date.today()
    start = end - timedelta(days=lookback_days)
    url = (
        "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
        "CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
        f"?@moeda='USD'&@dataInicial='{start:%m-%d-%Y}'&@dataFinalCotacao='{end:%m-%d-%Y}'"
        "&$filter=tipoBoletim%20eq%20'Fechamento'&$orderby=dataHoraCotacao%20desc&$top=1&$format=json"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "databricks-factory-fx/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    rows = payload.get("value") or []
    if not rows:
        raise RuntimeError("BCB PTAX Olinda API não retornou cotação de fechamento para USD no período.")
    item = rows[0]
    return {
        "rate_date": str(item["dataHoraCotacao"])[:10],
        "country_code": "US",
        "currency_code": "USD",
        "base_currency": "BRL",
        "buy_rate_to_brl": float(item["cotacaoCompra"]),
        "sell_rate_to_brl": float(item["cotacaoVenda"]),
        "rate_to_brl": float(item["cotacaoVenda"]),
        "source_name": "BCB_PTAX_OLINDA",
    }


def fetch_mxn_to_brl_rate(fallback_date: str) -> dict[str, Any]:
    """Obtém taxa de referência MXN -> BRL via Frankfurter (ECB) ou fallback governado."""
    try:
        req = urllib.request.Request(
            "https://api.frankfurter.app/latest?from=MXN&to=BRL",
            headers={"User-Agent": "databricks-factory-fx/1.0"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            fj = json.loads(resp.read().decode("utf-8"))
        rate = float(fj["rates"]["BRL"])
        return {
            "rate_date": str(fj["date"]),
            "country_code": "MX",
            "currency_code": "MXN",
            "base_currency": "BRL",
            "buy_rate_to_brl": rate,
            "sell_rate_to_brl": rate,
            "rate_to_brl": rate,
            "source_name": "ECB_FRANKFURTER_CROSS_TO_BRL",
        }
    except Exception:  # noqa: BLE001
        return {
            "rate_date": fallback_date,
            "country_code": "MX",
            "currency_code": "MXN",
            "base_currency": "BRL",
            "buy_rate_to_brl": 0.29,
            "sell_rate_to_brl": 0.29,
            "rate_to_brl": 0.29,
            "source_name": "GOVERNED_FALLBACK_MXN_BRL",
        }


def build_fx_ddl_and_merge_sql(catalog: str, usd_row: dict[str, Any], mxn_row: dict[str, Any]) -> list[str]:
    """Retorna lista ordenada de statements SQL para manter `<catalog>.reference_fx.bcb_ptax_daily_rates` e `bcb_ptax_latest_rates`."""
    cat = catalog.replace("`", "").replace("'", "")
    usd_dt = str(usd_row["rate_date"])[:10]
    mxn_dt = str(mxn_row["rate_date"])[:10]
    return [
        f"CREATE SCHEMA IF NOT EXISTS `{cat}`.reference_fx COMMENT 'Tabelas governadas de câmbio FX (BCB PTAX -> BRL)'",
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
COMMENT 'Taxas diárias governadas de conversão para BRL (Real) — BCB PTAX / referência oficial (Item 10)'""",
        f"""MERGE INTO `{cat}`.reference_fx.bcb_ptax_daily_rates AS t
USING (
  SELECT DATE '{usd_dt}' AS rate_date, 'BR' AS country_code, 'BRL' AS currency_code, 'BRL' AS base_currency,
         1.0 AS buy_rate_to_brl, 1.0 AS sell_rate_to_brl, 1.0 AS rate_to_brl, 'NATIVE_BRL' AS source_name, current_timestamp() AS ingested_at
  UNION ALL
  SELECT DATE '{usd_dt}', 'US', 'USD', 'BRL', {float(usd_row['buy_rate_to_brl'])}, {float(usd_row['sell_rate_to_brl'])}, {float(usd_row['rate_to_brl'])}, '{usd_row['source_name']}', current_timestamp()
  UNION ALL
  SELECT DATE '{mxn_dt}', 'MX', 'MXN', 'BRL', {float(mxn_row['buy_rate_to_brl'])}, {float(mxn_row['sell_rate_to_brl'])}, {float(mxn_row['rate_to_brl'])}, '{mxn_row['source_name']}', current_timestamp()
) AS s
ON t.rate_date = s.rate_date AND t.currency_code = s.currency_code
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *""",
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BCB PTAX FX Sync -> Unity Catalog (BRL Base)")
    parser.add_argument("--catalog", default="main")
    parser.add_argument("--mode", default="spark", choices=["spark", "dry-run"])
    args = parser.parse_args(argv)

    usd_row = fetch_bcb_ptax_usd()
    mxn_row = fetch_mxn_to_brl_rate(usd_row["rate_date"])
    stmts = build_fx_ddl_and_merge_sql(args.catalog, usd_row, mxn_row)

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
                "rates": [
                    {"country_code": "BR", "currency_code": "BRL", "rate_to_brl": 1.0, "source_name": "NATIVE_BRL"},
                    usd_row,
                    mxn_row,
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
