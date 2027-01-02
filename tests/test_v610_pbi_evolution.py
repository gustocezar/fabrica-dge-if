"""TDD Gate (DEM-026 / v6.1.0): Assisted M->UC mapper, validated dados.json data binder, and DAX complex planner (incl. PySpark)."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

from databricks_factory.powerbi.preview_server import validate_utf8_no_mojibake

REPO_ROOT = Path(__file__).resolve().parents[1]
ARCH_DIR = REPO_ROOT / "docs" / "architecture"
PARENT_APRES = REPO_ROOT.parent / "apresentacoes"


def _build_synthetic_pbit_with_m_and_dax(path: Path) -> None:
    schema = {
        "name": "SyntheticV610Model",
        "model": {
            "tables": [
                {
                    "name": "Vendas",
                    "columns": [
                        {"name": "order_id"},
                        {"name": "regiao"},
                        {"name": "currency"},
                        {"name": "preco"},
                        {"name": "qtd"},
                        {"name": "valor"},
                    ],
                    "measures": [
                        {"name": "Receita Total", "expression": "SUM(Vendas[valor])"},
                        {"name": "Receita Calculada Linha", "expression": "SUMX(Vendas, Vendas[preco] * Vendas[qtd])"},
                        {"name": "Ranking Regiao", "expression": "RANKX(ALL(Vendas[regiao]), [Receita Total])"},
                    ],
                }
            ],
            "relationships": [],
        },
    }
    layout = {
        "sections": [
            {
                "displayName": "Visao Executiva",
                "visualContainers": [
                    {
                        "config": json.dumps(
                            {
                                "name": "vis_card_1",
                                "singleVisual": {
                                    "visualType": "card",
                                    "projections": {
                                        "Values": [{"queryRef": "Vendas.Receita Total"}]
                                    },
                                },
                            }
                        )
                    }
                ],
            }
        ]
    }
    # Embedded DataMashup ZIP with Section1.m
    section_m = """section Section1;
shared Vendas = let
    Source = Databricks.Catalogs("https://workspace-demo.cloud.databricks.com", "/sql/1.0/warehouses/demo123"),
    analytics_Database = Source{[Name="analytics",Kind="Database"]}[Data],
    finance_Schema = analytics_Database{[Name="finance",Kind="Schema"]}[Data],
    gold_orders_Table = finance_Schema{[Name="gold_orders",Kind="Table"]}[Data]
in
    gold_orders_Table;
"""
    mashup_buf = io.BytesIO()
    with zipfile.ZipFile(mashup_buf, "w") as mzf:
        mzf.writestr("Formulas/Section1.m", section_m.encode("utf-8"))
    mashup_bytes = b"\x00\x00\x00\x00" + mashup_buf.getvalue()

    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("DataModelSchema", json.dumps(schema).encode("utf-16-le"))
        zf.writestr("Report/Layout", json.dumps(layout).encode("utf-16-le"))
        zf.writestr("DataMashup", mashup_bytes)


def test_uc_mapper_databricks_sql_and_external_sources() -> None:
    from databricks_factory.powerbi.powerquery_uc_mapper import (
        extract_uc_suggestions_from_m_queries,
    )

    m_queries = [
        {
            "name": "FatoPedidos",
            "expression": (
                'let Source = Databricks.Catalogs("https://ws.example.com", "/sql/1.0/warehouses/wh1"), '
                'c = Source{[Name="main",Kind="Database"]}[Data], '
                's = c{[Name="orders_gold",Kind="Schema"]}[Data], '
                't = s{[Name="gold_orders_daily",Kind="Table"]}[Data] in t'
            ),
        },
        {
            "name": "DimClienteERP",
            "expression": (
                'let Source = Sql.Database("sql.internal.local", "ERP_DB"), '
                't = Source{[Schema="dbo",Item="Clientes"]}[Data] in t'
            ),
        },
        {
            "name": "PlanilhaMetas",
            "expression": 'let Source = Excel.Workbook(File.Contents("C:\\dados\\metas.xlsx")) in Source',
        },
    ]

    result = extract_uc_suggestions_from_m_queries(m_queries)
    by_name = {item["table_name"]: item for item in result["suggestions"]}

    assert by_name["FatoPedidos"]["source_kind"] == "databricks_uc"
    assert by_name["FatoPedidos"]["uc_fqn"] == "main.orders_gold.gold_orders_daily"
    assert by_name["FatoPedidos"]["confidence"] == "high"
    assert by_name["FatoPedidos"]["status"] == "suggested_awaiting_confirmation"
    assert by_name["FatoPedidos"]["is_unity_catalog_candidate"] is True

    assert by_name["DimClienteERP"]["source_kind"] == "sql_database"
    assert by_name["DimClienteERP"]["schema"] == "dbo"
    assert by_name["DimClienteERP"]["table"] == "Clientes"
    assert by_name["DimClienteERP"]["status"] == "suggested_awaiting_confirmation"

    assert by_name["PlanilhaMetas"]["source_kind"] == "external_file"
    assert by_name["PlanilhaMetas"]["is_unity_catalog_candidate"] is False
    assert by_name["PlanilhaMetas"]["status"] == "suggested_awaiting_confirmation"

    # Never auto-confirms without human sign-off
    assert all(s["status"] == "suggested_awaiting_confirmation" for s in result["suggestions"])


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


def test_dax_planner_mn_sumx_rankx_and_pyspark_cte_numeric_verification() -> None:
    _ensure_java_home()
    from pyspark.sql import SparkSession

    from databricks_factory.powerbi.dax_assisted_planner import build_assisted_dax_plan

    # 1. Many-to-many bridge plan
    mn_plan = build_assisted_dax_plan(
        measure_name="Premio por Produto",
        dax_expression="SUM(Fato[valor])",
        diagnostic_codes=["MANY_TO_MANY_BLOCKED"],
        relationships=[
            {
                "from_table": "Fato",
                "from_column": "id_produto",
                "to_table": "DimProduto",
                "to_column": "id_produto",
                "cardinality": "many_to_many",
            }
        ],
    )
    assert mn_plan["original_status"] == "pending"
    assert mn_plan["requires_human_approval"] is True
    assert mn_plan["pattern"] == "many_to_many_bridge"
    assert "SELECT DISTINCT" in mn_plan["proposed_sql"]
    assert "bridge_" in mn_plan["proposed_sql"].lower()

    # 2. SUMX row-level CTE plan + REAL PySpark execution against hand-computed value
    sumx_plan = build_assisted_dax_plan(
        measure_name="Receita Calculada Linha",
        dax_expression="SUMX(Vendas, Vendas[preco] * Vendas[qtd])",
        diagnostic_codes=["UNSUPPORTED_ROW_ITERATOR"],
    )
    assert sumx_plan["original_status"] == "pending"
    assert sumx_plan["requires_human_approval"] is True
    assert sumx_plan["pattern"] == "sumx_row_eval_cte"
    assert "WITH row_eval AS" in sumx_plan["proposed_sql"]

    spark = (
        SparkSession.builder.master("local[1]")
        .appName("test_v610_dax_planner_sumx")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    try:
        rows = [(10.0, 2), (25.5, 4), (5.0, 3)]
        spark.createDataFrame(rows, ["preco", "qtd"]).createOrReplaceTempView("Vendas")
        got = float(spark.sql(sumx_plan["proposed_sql"]).collect()[0][0])
        expected = 10.0 * 2 + 25.5 * 4 + 5.0 * 3  # 137.0
        assert got == pytest.approx(expected, rel=1e-9), f"SUMX CTE divergiu: got={got}, expected={expected}"
    finally:
        spark.stop()

    # 3. RANKX / Top N window CTE plan
    rankx_plan = build_assisted_dax_plan(
        measure_name="Ranking Regiao",
        dax_expression="RANKX(ALL(Vendas[regiao]), [Receita Total])",
        diagnostic_codes=["UNSUPPORTED_ROW_ITERATOR"],
    )
    assert rankx_plan["original_status"] == "pending"
    assert rankx_plan["requires_human_approval"] is True
    assert rankx_plan["pattern"] == "rankx_topn_window_cte"
    assert "DENSE_RANK()" in rankx_plan["proposed_sql"]


def test_data_binder_clean_checkpoint_generates_4_style_html_and_tsx(tmp_path: Path) -> None:
    run_dir = tmp_path / "sql_run"
    results_dir = run_dir / "results"
    results_dir.mkdir(parents=True)

    result_payload = {
        "query_id": "q_revenue_br",
        "visual_ref": "card_receita_br",
        "sql_sha256": "a" * 64,
        "statement_id": "stmt-clean-001",
        "status": "succeeded",
        "columns": ["country", "currency", "net_revenue", "completed_orders"],
        "rows_returned": 2,
        "total_row_count": 2,
        "truncated": False,
        "saved_at_utc": "2027-01-01T22:00:00+00:00",
        "rows": [
            ["BR-SP", "BRL", 12500.5, 40],
            ["BR-RJ", "BRL", 7500.25, 25],
        ],
    }
    (results_dir / "q_revenue_br.json").write_text(json.dumps(result_payload), encoding="utf-8")
    checkpoint = {
        "schema_version": "1.0",
        "queries": {
            "q_revenue_br": {
                "query_id": "q_revenue_br",
                "status": "succeeded",
                "sql_sha256": "a" * 64,
                "statement_id": "stmt-clean-001",
                "rows_returned": 2,
                "total_row_count": 2,
                "truncated": False,
                "result_file": "q_revenue_br.json",
            }
        },
    }
    (run_dir / "checkpoint.json").write_text(json.dumps(checkpoint), encoding="utf-8")

    out_dir = tmp_path / "bound_out"
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "pbi-bind-data.py"),
            "--input",
            str(run_dir),
            "--out-dir",
            str(out_dir),
            "--title",
            "Relatorio Executivo BR",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"pbi-bind-data.py falhou: {proc.stdout}\n{proc.stderr}"

    report = json.loads((out_dir / "bind_report.json").read_text(encoding="utf-8"))
    assert report["ok"] is True
    assert report["status"] == "DATA_BOUND_AWAITING_HOMOLOGATION"
    assert report["bound_count"] == 1
    assert report["blocked_count"] == 0
    assert report["mixed_currencies"] is False

    html_txt = (out_dir / "bound_dashboard.html").read_text(encoding="utf-8")
    for theme_id in ("mirror", "executive-clean", "operational-drilldown", "dark-databricks"):
        assert theme_id in html_txt, f"bound_dashboard.html deve oferecer tema {theme_id}"
    assert "aguardando referência Desktop para HOMOLOGATED" in html_txt
    assert "BR-SP" in html_txt
    assert "12500.5" in html_txt or "12.500,50" in html_txt
    assert validate_utf8_no_mojibake(out_dir)["ok"] is True

    ts_txt = (out_dir / "BoundDashboardData.ts").read_text(encoding="utf-8")
    assert "export const BOUND_DASHBOARD_DATA" in ts_txt
    assert "stmt-clean-001" in ts_txt
    assert "q_revenue_br" in ts_txt


def test_data_binder_blocks_truncated_failed_and_non_finite_values(tmp_path: Path) -> None:
    from databricks_factory.powerbi.data_binder import bind_consulted_data

    dados_path = tmp_path / "dados.json"
    dados_payload = {
        "queries": [
            {
                "query_id": "q_trunc",
                "status": "succeeded",
                "truncated": True,
                "rows_returned": 50000,
                "total_row_count": 72000,
                "columns": ["country", "net_revenue"],
                "rows": [["BR", 100.0]],
            },
            {
                "query_id": "q_fail",
                "status": "failed",
                "error": "Warehouse timeout",
                "columns": [],
                "rows": [],
            },
            {
                "query_id": "q_nan",
                "status": "succeeded",
                "truncated": False,
                "rows_returned": 1,
                "total_row_count": 1,
                "columns": ["country", "net_revenue"],
                "rows": [["BR", "NaN"]],
            },
        ]
    }
    dados_path.write_text(json.dumps(dados_payload), encoding="utf-8")

    out_dir = tmp_path / "blocked_out"
    report = bind_consulted_data(dados_path, out_dir, title="Teste Bloqueios")

    assert report["ok"] is False
    assert report["status"] == "BLOCKED_INCOMPLETE_DATA"
    assert report["bound_count"] == 0
    assert report["blocked_count"] == 3
    codes = {b["query_id"]: b["reason_code"] for b in report["blocked_queries"]}
    assert codes["q_trunc"] == "TRUNCATED_RESULT"
    assert codes["q_fail"] == "QUERY_FAILED"
    assert codes["q_nan"] == "NON_FINITE_NUMERIC_VALUE"

    html_txt = (out_dir / "bound_dashboard.html").read_text(encoding="utf-8")
    assert "TRUNCATED_RESULT" in html_txt
    assert "NON_FINITE_NUMERIC_VALUE" in html_txt


def test_data_binder_mixed_currency_guard(tmp_path: Path) -> None:
    from databricks_factory.powerbi.data_binder import bind_consulted_data

    dados_path = tmp_path / "dados_multi.json"
    dados_path.write_text(
        json.dumps(
            {
                "queries": [
                    {
                        "query_id": "q_multi",
                        "status": "succeeded",
                        "truncated": False,
                        "rows_returned": 2,
                        "total_row_count": 2,
                        "columns": ["country", "currency", "net_revenue"],
                        "rows": [
                            ["BR", "BRL", 1000.0],
                            ["US", "USD", 500.0],
                        ],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    out_dir = tmp_path / "multi_out"
    report = bind_consulted_data(dados_path, out_dir, title="Multimoneda")

    assert report["ok"] is True
    assert report["mixed_currencies"] is True
    assert set(report["currencies_detected"]) == {"BRL", "USD"}
    html_txt = (out_dir / "bound_dashboard.html").read_text(encoding="utf-8")
    assert "Múltiplas moedas detectadas" in html_txt


def test_orchestrator_v610_integrates_uc_suggestions_dax_plans_and_optional_dados_binding(tmp_path: Path) -> None:
    pbit_path = tmp_path / "modelo_v610.pbit"
    _build_synthetic_pbit_with_m_and_dax(pbit_path)

    dados_path = tmp_path / "dados.json"
    dados_path.write_text(
        json.dumps(
            {
                "queries": [
                    {
                        "query_id": "q_exec",
                        "status": "succeeded",
                        "truncated": False,
                        "rows_returned": 1,
                        "total_row_count": 1,
                        "columns": ["regiao", "currency", "valor"],
                        "rows": [["SUL", "BRL", 4500.0]],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    spec = importlib.util.spec_from_file_location(
        "pbi_orch_v610", REPO_ROOT / "scripts" / "pbi-migration-orchestrator.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    out_dir = tmp_path / "orch_out"
    report = mod.run_migration_pipeline(pbit_path, out_dir, dados_json_path=dados_path, framework_version="v6.1.0")

    assert report["ok"] is True
    assert (out_dir / "uc_source_suggestions.json").is_file()
    assert (out_dir / "dax_assisted_plans.json").is_file()
    assert (out_dir / "bound_dashboard.html").is_file()
    assert (out_dir / "BoundDashboardData.ts").is_file()
    assert (out_dir / "bind_report.json").is_file()

    uc_sug = json.loads((out_dir / "uc_source_suggestions.json").read_text(encoding="utf-8"))
    assert any(s["uc_fqn"] == "analytics.finance.gold_orders" for s in uc_sug["suggestions"])
    assert all(s["status"] == "suggested_awaiting_confirmation" for s in uc_sug["suggestions"])

    dax_plans = json.loads((out_dir / "dax_assisted_plans.json").read_text(encoding="utf-8"))
    patterns = {p["measure_name"]: p["pattern"] for p in dax_plans["plans"]}
    assert patterns["Receita Calculada Linha"] == "sumx_row_eval_cte"
    assert patterns["Ranking Regiao"] == "rankx_topn_window_cte"
    assert all(p["original_status"] == "pending" and p["requires_human_approval"] is True for p in dax_plans["plans"])


def test_v610_blueprint_docs_portal_and_decks_synced() -> None:
    bp = yaml.safe_load((REPO_ROOT / "docs" / "spec" / "factory-blueprint.yaml").read_text(encoding="utf-8"))
    ver_str = str(bp.get("spec_version") or "").strip()
    assert tuple(int(x) for x in ver_str.split(".")) >= (6, 1, 0), f"spec_version esperado >= 6.1.0, atual: {ver_str!r}"
    assert (bp.get("scripts") or {}).get("pbi_bind_data") == "scripts/pbi-bind-data.py"
    assert (REPO_ROOT / "scripts" / "pbi-bind-data.py").is_file()

    for rel in (
        "README.md",
        "docs/USER-PLAYBOOK.md",
        "docs/OPERATIONAL_RUNBOOK.md",
        "docs/RELEASE-v5.0-AUDIT.md",
        "apps/factory_portal/public/index.html",
        "apps/factory_portal/server/index.mjs",
        "scripts/setup-windows.ps1",
    ):
        txt = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert "v6.1.0" in txt, f"{rel} deve referenciar v6.1.0"

    assert validate_utf8_no_mojibake(ARCH_DIR)["ok"] is True
    hub = (ARCH_DIR / "00-central-apresentacoes.html").read_text(encoding="utf-8")
    deck6 = (ARCH_DIR / "06-entregaveis-fluxo-agentico-personas.html").read_text(encoding="utf-8")
    assert "v6.1.0" in hub
    assert "v6.1.0" in deck6
    if PARENT_APRES.exists():
        assert (PARENT_APRES / "index.html").read_text(encoding="utf-8") == hub
        assert (PARENT_APRES / "06-entregaveis-fluxo-agentico-personas.html").read_text(encoding="utf-8") == deck6

    for tag in ("v5.6.2", "v6.0.0"):
        chk = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-list", "-n", "1", tag],
            capture_output=True,
            text=True,
            check=False,
        )
        if chk.returncode == 0:
            anc = subprocess.run(
                ["git", "-C", str(REPO_ROOT), "merge-base", "--is-ancestor", tag, "HEAD"],
                capture_output=True,
                text=True,
                check=False,
            )
            assert anc.returncode == 0, f"Tag histórica {tag} deixou de ser ancestral de HEAD"
