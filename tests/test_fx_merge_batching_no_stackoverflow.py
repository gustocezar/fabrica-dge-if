"""Regression test (TDD) for live Databricks Serverless Spark Connect StackOverflowError:
730 days of historical USD + MXN + BRL rows (~1,000+ rows) must NOT emit a single
deeply-nested UNION ALL query in `build_fx_ddl_and_merge_sql`. Instead, it must
use flat VALUES clauses in bounded batches (<= 200 rows per MERGE) and execute cleanly
in PySpark.
"""

from __future__ import annotations

import os
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

from databricks_factory.metrics import bcb_ptax_sync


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


def test_fx_merge_730d_history_uses_batched_values_without_deep_union_all() -> None:
    start = date(2025, 1, 1)
    usd_rows = [
        {
            "rate_date": (start + timedelta(days=i)).isoformat(),
            "country_code": "US",
            "currency_code": "USD",
            "base_currency": "BRL",
            "buy_rate_to_brl": 5.40 + (i % 10) * 0.01,
            "sell_rate_to_brl": 5.41 + (i % 10) * 0.01,
            "rate_to_brl": 5.41 + (i % 10) * 0.01,
            "source_name": "BCB_PTAX_OLINDA",
        }
        for i in range(520)
    ]
    mxn_rows = [
        {
            "rate_date": (start + timedelta(days=i)).isoformat(),
            "country_code": "MX",
            "currency_code": "MXN",
            "base_currency": "BRL",
            "buy_rate_to_brl": 0.28 + (i % 5) * 0.002,
            "sell_rate_to_brl": 0.28 + (i % 5) * 0.002,
            "rate_to_brl": 0.28 + (i % 5) * 0.002,
            "source_name": "ECB_FRANKFURTER_CROSS_TO_BRL",
        }
        for i in range(520)
    ]

    stmts = bcb_ptax_sync.build_fx_ddl_and_merge_sql("main", usd_rows, mxn_rows)
    merge_stmts = [s for s in stmts if "MERGE INTO" in s]
    assert len(merge_stmts) >= 5, (
        f"1.040+ linhas FX deveriam ser particionadas em lotes de MERGE (<=200 linhas/lote), obtido {len(merge_stmts)}"
    )
    for ms in merge_stmts:
        assert "UNION ALL" not in ms, "MERGE não deve encadear UNION ALL (causa StackOverflowError no Catalyst)"
        assert "VALUES" in ms, "MERGE deve usar cláusula flat VALUES (...) para profundidade O(1) no parser"


def test_fx_merge_batched_values_executes_cleanly_in_pyspark() -> None:
    _ensure_java_home()
    pyspark = pytest.importorskip("pyspark")
    spark = (
        pyspark.sql.SparkSession.builder.master("local[1]")
        .appName("test-fx-merge-batching")
        .getOrCreate()
    )
    start = date(2025, 1, 1)
    usd_rows = [
        {
            "rate_date": (start + timedelta(days=i)).isoformat(),
            "country_code": "US",
            "currency_code": "USD",
            "base_currency": "BRL",
            "buy_rate_to_brl": 5.50,
            "sell_rate_to_brl": 5.51,
            "rate_to_brl": 5.51,
            "source_name": "BCB_PTAX_OLINDA",
        }
        for i in range(250)
    ]
    mxn_rows = [
        {
            "rate_date": (start + timedelta(days=i)).isoformat(),
            "country_code": "MX",
            "currency_code": "MXN",
            "base_currency": "BRL",
            "buy_rate_to_brl": 0.29,
            "sell_rate_to_brl": 0.29,
            "rate_to_brl": 0.29,
            "source_name": "ECB_FRANKFURTER_CROSS_TO_BRL",
        }
        for i in range(250)
    ]
    stmts = bcb_ptax_sync.build_fx_ddl_and_merge_sql("main", usd_rows, mxn_rows)
    merge_stmts = [s for s in stmts if "MERGE INTO" in s]
    total_rows = 0
    for ms in merge_stmts:
        m = re.search(r"USING\s*\((.*)\)\s*AS\s+s", ms, flags=re.DOTALL)
        assert m, "Subquery USING (...) ausente no MERGE"
        rows = spark.sql(m.group(1)).collect()
        total_rows += len(rows)
    # 250 BRL + 250 USD + 250 MXN = 750 rows
    assert total_rows == 750
