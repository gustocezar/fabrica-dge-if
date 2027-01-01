"""TDD tests for Rodada 6 A1: DAX translator must never mark wrong/invalid SQL as translated.

Every case from CONSERTOS-GEMINI-RODADA-6.md table A1 is tested.
Every case that remains `translated` is executed in local PySpark and compared against
hand-calculated expected values (SQL text checks alone are never sufficient).
"""

from __future__ import annotations

import datetime
import math
import os
from pathlib import Path

import pytest

from databricks_factory.powerbi.dax_translator import (
    Relationship,
    SemanticModel,
    TableSchema,
    VisualContext,
    translate_dax_measure,
)


def _ensure_java_home() -> None:
    if os.environ.get("JAVA_HOME"):
        return
    for candidate in (
        "/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home",
        "/usr/local/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home",
        "/usr/lib/jvm/java-17-openjdk-amd64",
    ):
        if Path(candidate).exists():
            os.environ["JAVA_HOME"] = candidate
            return


@pytest.fixture(scope="module")
def spark():
    _ensure_java_home()
    from pyspark.sql import SparkSession

    session = (
        SparkSession.builder.master("local[1]")
        .appName("test-r6-a1-dax-translator")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "1")
        .getOrCreate()
    )

    # Table V (sales with dates and regions)
    session.createDataFrame(
        [
            ("S", 10.0, datetime.date(2025, 12, 31), datetime.date(2025, 12, 31)),
            ("S", 25.0, datetime.date(2026, 1, 1), datetime.date(2026, 1, 2)),
            ("N", 40.0, datetime.date(2026, 2, 10), datetime.date(2026, 2, 10)),
            ("E", 100.0, datetime.date(2026, 3, 15), datetime.date(2026, 3, 20)),
        ],
        schema="regiao string, valor double, data date, data2 date",
    ).createOrReplaceTempView("V")

    # Tables Clientes (one side) and Vendas (many side) — exact 0.0667 vs 0.0286 scenario
    # Clientes total limite = 1000 + 500 = 1500
    # Vendas (4 sales for client 1, total valor = 25*4 = 100)
    # Exact DIVIDE(SUM(Vendas[valor]), SUM(Clientes[limite])) = 100 / 1500 = 0.0666666667
    # Buggy Clientes LEFT JOIN Vendas duplicates client 1's 1000 four times -> 100 / 4500 or 100 / 3500
    session.createDataFrame(
        [
            (1, 1000.0),
            (2, 500.0),
        ],
        schema="cliente_id int, limite double",
    ).createOrReplaceTempView("Clientes")

    session.createDataFrame(
        [
            (101, 1, "S", 25.0),
            (102, 1, "S", 25.0),
            (103, 1, "N", 25.0),
            (104, 1, "N", 25.0),
        ],
        schema="venda_id int, cliente_id int, regiao string, valor double",
    ).createOrReplaceTempView("Vendas")

    # Table with spaces in table and column names
    session.createDataFrame(
        [
            (1, 120.5),
            (2, 79.5),
        ],
        schema="`Id Venda` int, `Valor Total` double",
    ).createOrReplaceTempView("`Fato Vendas`")

    # Tables for TREATAS
    session.createDataFrame(
        [
            ("S", "Tier1"),
            ("N", "Tier2"),
        ],
        schema="regiao string, tier string",
    ).createOrReplaceTempView("SegFiltro")

    yield session


def _r6_model() -> SemanticModel:
    return SemanticModel(
        tables={
            "V": TableSchema(name="V", columns=["regiao", "valor", "data", "data2"]),
            "Clientes": TableSchema(name="Clientes", columns=["cliente_id", "limite"]),
            "Vendas": TableSchema(name="Vendas", columns=["venda_id", "cliente_id", "regiao", "valor"]),
            "Fato Vendas": TableSchema(name="Fato Vendas", columns=["Id Venda", "Valor Total"]),
            "SegFiltro": TableSchema(name="SegFiltro", columns=["regiao", "tier"]),
        },
        relationships=[
            Relationship(
                from_table="Vendas",
                from_column="cliente_id",
                to_table="Clientes",
                to_column="cliente_id",
                is_active=True,
                cardinality="many_to_one",
                cross_filtering="one_direction",
            ),
        ],
    )


def test_r6_a1_or_and_filters_never_become_single_string_and_match_hand_calc(spark):
    model = _r6_model()

    # Case 1a: OR (||) -> S (10 + 25) + N (40) = 75.0
    res_or = translate_dax_measure(
        "Valor S ou N",
        'CALCULATE(SUM(V[valor]), V[regiao]="S" || V[regiao]="N")',
        model,
    )
    if res_or.translation_status == "translated":
        assert res_or.sql is not None
        rows = spark.sql(res_or.sql).collect()
        assert len(rows) == 1
        assert math.isclose(float(rows[0]["metric_value"]), 75.0, rel_tol=1e-9)
    else:
        assert res_or.translation_status == "pending"
        assert res_or.sql is None

    # Case 1b: AND (&&) -> S with valor >= 20 => 25.0
    res_and = translate_dax_measure(
        "Valor S alto",
        'CALCULATE(SUM(V[valor]), V[regiao]="S" && V[valor]>=20)',
        model,
    )
    if res_and.translation_status == "translated":
        assert res_and.sql is not None
        rows = spark.sql(res_and.sql).collect()
        assert len(rows) == 1
        assert math.isclose(float(rows[0]["metric_value"]), 25.0, rel_tol=1e-9)
    else:
        assert res_and.translation_status == "pending"
        assert res_and.sql is None


def test_r6_a1_cross_table_divide_avoids_join_duplication_and_matches_hand_calc(spark):
    model = _r6_model()
    res = translate_dax_measure(
        "Utilizacao Limite",
        "DIVIDE(SUM(Vendas[valor]), SUM(Clientes[limite]))",
        model,
    )
    # Expected hand-calculated value: 100.0 / 1500.0 = 0.0666666667 (NOT 0.0286 / 0.0222)
    if res.translation_status == "translated":
        assert res.sql is not None
        rows = spark.sql(res.sql).collect()
        assert len(rows) == 1
        assert math.isclose(float(rows[0]["metric_value"]), 100.0 / 1500.0, rel_tol=1e-6)
    else:
        assert res.translation_status == "pending"
        assert res.sql is None


def test_r6_a1_one_side_column_grouped_by_many_side_is_pending():
    model = _r6_model()
    ctx = VisualContext(
        visual_id="vis_limite_por_regiao",
        visual_type="table",
        group_by_columns=["Vendas.regiao"],
    )
    res = translate_dax_measure("Limite por Regiao", "SUM(Clientes[limite])", model, visual_context=ctx)
    assert res.translation_status == "pending"
    assert res.sql is None
    assert any("ONE_SIDE" in d.code for d in res.diagnostics)


def test_r6_a1_filter_on_same_column_as_group_by_is_pending():
    model = _r6_model()
    ctx = VisualContext(
        visual_id="vis_regiao_override",
        visual_type="table",
        group_by_columns=["V.regiao"],
    )
    res = translate_dax_measure(
        "Valor S em Todas Regioes",
        'CALCULATE(SUM(V[valor]), V[regiao]="S")',
        model,
        visual_context=ctx,
    )
    assert res.translation_status == "pending"
    assert res.sql is None
    assert any("GROUPBY" in d.code for d in res.diagnostics)


def test_r6_a1_countrows_with_filter_or_virtual_var_is_pending():
    model = _r6_model()

    res_filter = translate_dax_measure("Qtd Maiores 10", "COUNTROWS(FILTER(V, V[valor]>10))", model)
    assert res_filter.translation_status == "pending"
    assert res_filter.sql is None

    res_var = translate_dax_measure(
        "Qtd Var",
        "VAR x = FILTER(V, V[valor]>10) RETURN COUNTROWS(x)",
        model,
    )
    assert res_var.translation_status == "pending"
    assert res_var.sql is None


def test_r6_a1_date_literal_uses_valid_databricks_sql_and_matches_hand_calc(spark):
    model = _r6_model()
    res = translate_dax_measure(
        "Valor 2026+",
        "CALCULATE(SUM(V[valor]), V[data] >= DATE(2026,1,1))",
        model,
    )
    # Hand calculation: rows with data >= 2026-01-01 => 25 + 40 + 100 = 165.0
    if res.translation_status == "translated":
        assert res.sql is not None
        assert "DATE(2026" not in res.sql
        rows = spark.sql(res.sql).collect()
        assert len(rows) == 1
        assert math.isclose(float(rows[0]["metric_value"]), 165.0, rel_tol=1e-9)
    else:
        assert res.translation_status == "pending"
        assert res.sql is None


def test_r6_a1_column_comparison_and_var_max_in_where_are_pending():
    model = _r6_model()

    res_col_cmp = translate_dax_measure(
        "Mesma Data",
        "CALCULATE(SUM(V[valor]), V[data] = V[data2])",
        model,
    )
    assert res_col_cmp.translation_status == "pending"
    assert res_col_cmp.sql is None

    res_var_max = translate_dax_measure(
        "Ultima Data",
        "VAR lim = MAX(V[data]) RETURN CALCULATE(SUM(V[valor]), V[data] = lim)",
        model,
    )
    assert res_var_max.translation_status == "pending"
    assert res_var_max.sql is None


def test_r6_a1_identifiers_with_spaces_are_backticked_and_run_in_spark(spark):
    model = _r6_model()
    res = translate_dax_measure("Total Fato", "SUM('Fato Vendas'[Valor Total])", model)
    assert res.translation_status == "translated"
    assert res.sql is not None
    assert "`Fato Vendas`.`Valor Total`" in res.sql
    rows = spark.sql(res.sql).collect()
    assert len(rows) == 1
    assert math.isclose(float(rows[0]["metric_value"]), 200.0, rel_tol=1e-9)


def test_r6_a1_treatas_values_ignores_visual_filters_so_must_be_pending_while_static_set_runs(spark):
    model = _r6_model()
    res_values = translate_dax_measure(
        "Vendas SegFiltro",
        "CALCULATE(SUM(V[valor]), TREATAS(VALUES(SegFiltro[regiao]), V[regiao]))",
        model,
    )
    assert res_values.translation_status == "pending"
    assert res_values.sql is None

    # Static literal set in TREATAS does not depend on visual filters -> exact 75.0 in Spark
    res_static = translate_dax_measure(
        "Vendas Static Set",
        'CALCULATE(SUM(V[valor]), TREATAS({"S", "N"}, V[regiao]))',
        model,
    )
    if res_static.translation_status == "translated":
        assert res_static.sql is not None
        rows = spark.sql(res_static.sql).collect()
        assert len(rows) == 1
        assert math.isclose(float(rows[0]["metric_value"]), 75.0, rel_tol=1e-9)
    else:
        assert res_static.translation_status == "pending"
        assert res_static.sql is None
