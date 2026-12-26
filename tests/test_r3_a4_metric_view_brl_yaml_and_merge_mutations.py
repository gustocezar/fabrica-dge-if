"""Rodada 3 — A4 (TDD com PySpark real): avalia medidas BRL e join direto do YAML da Metric View, valida MERGE e prova reprovação das 4 mutações."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
import yaml

from databricks_factory.metrics import bcb_ptax_sync

REPO_ROOT = Path(__file__).resolve().parents[1]
MV_SQL_PATHS = [
    REPO_ROOT / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql",
    REPO_ROOT / "src" / "databricks_factory" / "metrics" / "targets" / "dev" / "orders_executive.metric_view.sql",
    REPO_ROOT / "src" / "databricks_factory" / "metrics" / "targets" / "hml" / "orders_executive.metric_view.sql",
    REPO_ROOT / "src" / "databricks_factory" / "metrics" / "targets" / "prod" / "orders_executive.metric_view.sql",
]


def _ensure_java_home() -> None:
    if os.environ.get("JAVA_HOME"):
        return
    for cand in (
        "/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home",
        "/usr/local/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home",
        "/usr/lib/jvm/java-17-openjdk-amd64",
        "/usr/lib/jvm/java-17-openjdk-arm64",
        "/usr/lib/jvm/default-java",
    ):
        if Path(cand).exists():
            os.environ["JAVA_HOME"] = cand
            os.environ["PATH"] = f"{cand}/bin:{os.environ.get('PATH', '')}"
            return


@pytest.fixture(scope="module")
def spark():
    _ensure_java_home()
    from pyspark.sql import SparkSession

    session = (
        SparkSession.builder.master("local[1]")
        .appName("test-r3-a4-mv-brl-mutations")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def _parse_mv_yaml(sql_text: str) -> dict:
    m = re.search(r"AS \$\$(.*?)\$\$", sql_text, flags=re.DOTALL)
    assert m, "Bloco YAML AS $$ ... $$ não encontrado no SQL da Metric View"
    return yaml.safe_load(m.group(1))


def _expand_measure_refs(expr: str, measures: dict[str, str], depth: int = 0) -> str:
    if depth > 6:
        raise ValueError(f"Recursão excessiva em MEASURE(): {expr}")
    pattern = re.compile(r"MEASURE\(`([^`]+)`\)")

    def _repl(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in measures:
            raise KeyError(f"Medida referenciada não encontrada no YAML: {name}")
        return f"({_expand_measure_refs(measures[name], measures, depth + 1)})"

    return pattern.sub(_repl, expr)


def _evaluate_metric_view_brl(spark, sql_text: str) -> dict[str, float | None]:
    """Executa no Spark SQL o join e as expressões literais em BRL extraídas do YAML da Metric View."""
    mv = _parse_mv_yaml(sql_text)
    join_def = mv["joins"][0]
    measures = {m["name"]: str(m["expr"]) for m in mv["measures"]}

    # Dados conhecidos em múltiplas datas e moedas:
    # - 2026-01-09 BR/BRL: gross=100, net=90, orders=2, taxa 2026-01-09=1.0 -> gross_brl=100, net_brl=90
    # - 2026-01-09 US/USD: gross=100, net=80, orders=2, taxa 2026-01-09=5.50 -> gross_brl=550, net_brl=440
    # - 2026-01-20 US/USD: gross=200, net=150, orders=3, taxa 2026-01-20=6.00 -> gross_brl=1200, net_brl=900
    # - 2026-01-20 MX/MXN: gross=1000, net=800, orders=3, taxa 2026-01-20=0.30 -> gross_brl=300, net_brl=240
    # Totais esperados: gross_brl=2150.0, net_brl=1670.0, discount_brl=480.0, avg_ticket_brl=167.0 (1670/10)
    source_df = spark.createDataFrame(
        [
            ("2026-01-09", "BR", "BRL", 2, 100.0, 90.0, "2026-01-09"),
            ("2026-01-09", "US", "USD", 2, 100.0, 80.0, "2026-01-09"),
            ("2026-01-20", "US", "USD", 3, 200.0, 150.0, "2026-01-20"),
            ("2026-01-20", "MX", "MXN", 3, 1000.0, 800.0, "2026-01-20"),
        ],
        ["order_date", "country_code", "currency_code", "completed_orders", "gross_revenue", "net_revenue", "fx_rate_date"],
    )
    fx_df = spark.createDataFrame(
        [
            ("2026-01-09", "BR", "BRL", "BRL", 1.0, 1.0, 1.0, "NATIVE_BRL"),
            ("2026-01-09", "US", "USD", "BRL", 5.49, 5.50, 5.50, "BCB_PTAX_OLINDA"),
            ("2026-01-09", "MX", "MXN", "BRL", 0.25, 0.25, 0.25, "ECB_FRANKFURTER_CROSS_TO_BRL"),
            ("2026-01-20", "BR", "BRL", "BRL", 1.0, 1.0, 1.0, "NATIVE_BRL"),
            ("2026-01-20", "US", "USD", "BRL", 5.99, 6.00, 6.00, "BCB_PTAX_OLINDA"),
            ("2026-01-20", "MX", "MXN", "BRL", 0.30, 0.30, 0.30, "ECB_FRANKFURTER_CROSS_TO_BRL"),
        ],
        ["rate_date", "country_code", "currency_code", "base_currency", "buy_rate_to_brl", "sell_rate_to_brl", "rate_to_brl", "source_name"],
    )
    source_df.createOrReplaceTempView("a4_gold_source")
    fx_df.createOrReplaceTempView("a4_fx_daily")

    gross_expr = _expand_measure_refs(measures["Gross Revenue (BRL)"], measures)
    net_expr = _expand_measure_refs(measures["Net Revenue (BRL)"], measures)
    disc_expr = _expand_measure_refs(measures["Discount Amount (BRL)"], measures)
    ticket_expr = _expand_measure_refs(measures["Average Ticket (BRL)"], measures)

    query = (
        f"SELECT ({gross_expr}) AS gross_brl, "
        f"({net_expr}) AS net_brl, "
        f"({disc_expr}) AS discount_brl, "
        f"({ticket_expr}) AS avg_ticket_brl "
        f"FROM a4_gold_source AS source "
        f"LEFT JOIN a4_fx_daily AS {join_def['name']} ON {join_def['on']}"
    )
    row = spark.sql(query).first()
    return {
        "gross_brl": float(row["gross_brl"]) if row["gross_brl"] is not None else None,
        "net_brl": float(row["net_brl"]) if row["net_brl"] is not None else None,
        "discount_brl": float(row["discount_brl"]) if row["discount_brl"] is not None else None,
        "avg_ticket_brl": float(row["avg_ticket_brl"]) if row["avg_ticket_brl"] is not None else None,
    }


def _assert_expected_brl(res: dict[str, float | None]) -> None:
    assert res["gross_brl"] == pytest.approx(2150.0, abs=0.01)
    assert res["net_brl"] == pytest.approx(1670.0, abs=0.01)
    assert res["discount_brl"] == pytest.approx(480.0, abs=0.01)
    assert res["avg_ticket_brl"] == pytest.approx(167.0, abs=0.01)


def test_a4_metric_view_yaml_computes_exact_brl_measures_for_template_and_all_targets(spark):
    """Todos os 4 arquivos SQL (template + dev/hml/prod) devem produzir os valores exatos em BRL ao executar o YAML no Spark."""
    for sql_path in MV_SQL_PATHS:
        res = _evaluate_metric_view_brl(spark, sql_path.read_text(encoding="utf-8"))
        _assert_expected_brl(res)


def test_a4_all_three_metric_view_mutations_fail_validation(spark):
    """Prova das 3 mutações na Metric View: * 1, / rate_to_brl e join errado devem TODAS reprovar."""
    base_sql = MV_SQL_PATHS[0].read_text(encoding="utf-8")

    # Mutação 1: net_revenue * 1 (sem conversão)
    mut_no_conv = base_sql.replace("source.net_revenue * dim_fx_ptax.rate_to_brl", "source.net_revenue * 1")
    assert mut_no_conv != base_sql
    with pytest.raises(AssertionError):
        _assert_expected_brl(_evaluate_metric_view_brl(spark, mut_no_conv))

    # Mutação 2: net_revenue / rate_to_brl (divisão invertida)
    mut_div = base_sql.replace("source.net_revenue * dim_fx_ptax.rate_to_brl", "source.net_revenue / dim_fx_ptax.rate_to_brl")
    assert mut_div != base_sql
    with pytest.raises(AssertionError):
        _assert_expected_brl(_evaluate_metric_view_brl(spark, mut_div))

    # Mutação 3: join incorreto (ex.: country_code vs currency_code, ou sem data histórica)
    mut_bad_join = base_sql.replace(
        "source.currency_code = dim_fx_ptax.currency_code AND source.fx_rate_date = dim_fx_ptax.rate_date",
        "source.country_code = dim_fx_ptax.currency_code",
    )
    assert mut_bad_join != base_sql
    with pytest.raises(AssertionError):
        _assert_expected_brl(_evaluate_metric_view_brl(spark, mut_bad_join))


def test_a4_merge_sql_executes_exact_usd_and_mxn_rates_and_rejects_swapped_currency_rows(spark):
    """Testa no Spark SQL os valores exatos gerados no MERGE e garante que gravar taxa MXN na linha do USD reprova."""
    usd_rows = [
        {"rate_date": "2026-01-09", "country_code": "US", "currency_code": "USD", "base_currency": "BRL", "buy_rate_to_brl": 5.49, "sell_rate_to_brl": 5.50, "rate_to_brl": 5.50, "source_name": "BCB_PTAX_OLINDA"},
        {"rate_date": "2026-01-20", "country_code": "US", "currency_code": "USD", "base_currency": "BRL", "buy_rate_to_brl": 5.99, "sell_rate_to_brl": 6.00, "rate_to_brl": 6.00, "source_name": "BCB_PTAX_OLINDA"},
    ]
    mxn_rows = [
        {"rate_date": "2026-01-09", "country_code": "MX", "currency_code": "MXN", "base_currency": "BRL", "buy_rate_to_brl": 0.25, "sell_rate_to_brl": 0.25, "rate_to_brl": 0.25, "source_name": "ECB_FRANKFURTER_CROSS_TO_BRL"},
        {"rate_date": "2026-01-20", "country_code": "MX", "currency_code": "MXN", "base_currency": "BRL", "buy_rate_to_brl": 0.30, "sell_rate_to_brl": 0.30, "rate_to_brl": 0.30, "source_name": "ECB_FRANKFURTER_CROSS_TO_BRL"},
    ]

    stmts = bcb_ptax_sync.build_fx_ddl_and_merge_sql("main", usd_rows, mxn_rows)
    merge_sql = next(s for s in stmts if "MERGE INTO" in s)
    m = re.search(r"USING\s*\((.*)\)\s*AS\s+s", merge_sql, flags=re.DOTALL)
    assert m, "Subquery USING (...) do MERGE não encontrada"

    merged_rows = {
        (str(r["rate_date"]), r["currency_code"]): r.asDict()
        for r in spark.sql(m.group(1)).collect()
    }
    assert merged_rows[("2026-01-09", "USD")]["country_code"] == "US"
    assert float(merged_rows[("2026-01-09", "USD")]["rate_to_brl"]) == pytest.approx(5.50)
    assert float(merged_rows[("2026-01-20", "USD")]["rate_to_brl"]) == pytest.approx(6.00)
    assert merged_rows[("2026-01-09", "MXN")]["country_code"] == "MX"
    assert float(merged_rows[("2026-01-09", "MXN")]["rate_to_brl"]) == pytest.approx(0.25)
    assert float(merged_rows[("2026-01-20", "MXN")]["rate_to_brl"]) == pytest.approx(0.30)
    assert float(merged_rows[("2026-01-09", "BRL")]["rate_to_brl"]) == pytest.approx(1.0)

    # Mutação 4: passar linha MXN no argumento usd_rows deve reprovar explicitamente (nunca gravar taxa do MXN em USD)
    with pytest.raises(ValueError, match="USD"):
        bcb_ptax_sync.build_fx_ddl_and_merge_sql("main", mxn_rows, mxn_rows)
