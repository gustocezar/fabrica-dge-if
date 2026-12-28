"""Rodada 3 — A3 (TDD): allowlist de moedas no contrato/Silver, NULL na Metric View sem taxa, e zero taxa fixa 5.0 no modo ao vivo."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

from databricks_factory.pipelines import orders_sdp
from databricks_factory.transformations.orders_medallion import transform_bronze_to_silver

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = REPO_ROOT / "src" / "databricks_factory" / "contracts" / "orders_contract.yaml"
MV_SQL_PATH = REPO_ROOT / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql"
PORTAL_SERVER = REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs"
BI_SERVER = REPO_ROOT / "apps" / "orders_bi_app" / "server" / "index.mjs"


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
        .appName("test-r3-a3-currency")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def _parse_mv_yaml(sql_text: str) -> dict:
    m = re.search(r"AS \$\$(.*?)\$\$", sql_text, flags=re.DOTALL)
    assert m, "Bloco YAML AS $$ ... $$ não encontrado"
    return yaml.safe_load(m.group(1))


def test_a3_contract_and_silver_quarantine_unknown_currency_zzz_and_cad(spark):
    """Contrato deve listar moedas permitidas e tanto Spark quanto Python devem mandar ZZZ e CAD para quarentena."""
    contract = yaml.safe_load(CONTRACT_PATH.read_text(encoding="utf-8"))
    allowed = contract["schema"]["silver"].get("allowed_currencies")
    assert allowed == ["BRL", "USD", "MXN"], f"allowed_currencies ausente/incorreto no contrato: {allowed}"

    rows = [
        ("ORD-BR", "C1", "a@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "BRL", "COMPLETED", 100.0, 0.0),
        ("ORD-ZZZ", "C2", "b@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "ZZZ", "COMPLETED", 500.0, 0.0),
        ("ORD-CAD", "C3", "c@ex.com", "2026-01-10", "2026-01-10T10:00:00Z", "CAD", "COMPLETED", 1000.0, 0.0),
    ]
    df = spark.createDataFrame(
        rows,
        ["order_id", "customer_id", "customer_email", "order_date", "updated_at", "currency", "status", "gross_amount", "discount_amount"],
    )
    validated = orders_sdp.build_silver_orders_validated(df)
    valid_ids = {r["order_id"] for r in orders_sdp.build_silver_orders_valid_stream(validated).collect()}
    q_map = {r["order_id"]: r["_quarantine_reason"] for r in orders_sdp.build_silver_orders_quarantine(validated).collect()}

    assert valid_ids == {"ORD-BR"}, f"Moeda desconhecida passou no Spark Silver: {valid_ids}"
    assert set(q_map.keys()) == {"ORD-ZZZ", "ORD-CAD"}
    assert "unsupported_currency" in q_map["ORD-ZZZ"] and "ZZZ" not in q_map["ORD-ZZZ"]
    assert "unsupported_currency" in q_map["ORD-CAD"] and "CAD" not in q_map["ORD-CAD"]

    py_res = transform_bronze_to_silver(
        [
            {"order_id": "ORD-BR", "customer_id": "C1", "order_date": "2026-01-10", "currency": "BRL", "status": "COMPLETED", "gross_amount": 100.0, "discount_amount": 0.0},
            {"order_id": "ORD-ZZZ", "customer_id": "C2", "order_date": "2026-01-10", "currency": "ZZZ", "status": "COMPLETED", "gross_amount": 500.0, "discount_amount": 0.0},
            {"order_id": "ORD-CAD", "customer_id": "C3", "order_date": "2026-01-10", "currency": "CAD", "status": "COMPLETED", "gross_amount": 1000.0, "discount_amount": 0.0},
        ]
    )
    assert [r["order_id"] for r in py_res.valid_records] == ["ORD-BR"]
    assert {r["order_id"] for r in py_res.quarantined_records} == {"ORD-ZZZ", "ORD-CAD"}


def test_a3_metric_view_brl_returns_null_instead_of_partial_sum_when_any_row_lacks_fx(spark):
    """BR 100 + CAD 1000 sem taxa NÃO pode devolver R$ 100 com 2 pedidos; Net Revenue (BRL) deve ser NULL."""
    mv = _parse_mv_yaml(MV_SQL_PATH.read_text(encoding="utf-8"))
    join_def = mv["joins"][0]
    measures = {m["name"]: m["expr"] for m in mv["measures"]}

    source_df = spark.createDataFrame(
        [
            ("2026-01-10", "BR", "BRL", 1, 100.0, 100.0, "2026-01-09"),
            ("2026-01-10", "CA", "CAD", 1, 1000.0, 1000.0, None),
        ],
        ["order_date", "country_code", "currency_code", "completed_orders", "gross_revenue", "net_revenue", "fx_rate_date"],
    )
    fx_df = spark.createDataFrame(
        [("2026-01-09", "BR", "BRL", "BRL", 1.0, 1.0, 1.0, "NATIVE_BRL")],
        ["rate_date", "country_code", "currency_code", "base_currency", "buy_rate_to_brl", "sell_rate_to_brl", "rate_to_brl", "source_name"],
    )
    source_df.createOrReplaceTempView("mv_a3_source")
    fx_df.createOrReplaceTempView("mv_a3_fx")

    sql = (
        f"SELECT ({measures['Gross Revenue (BRL)']}) AS gross_brl, "
        f"({measures['Net Revenue (BRL)']}) AS net_brl, "
        f"({measures['Completed Orders']}) AS completed_orders "
        f"FROM mv_a3_source AS source "
        f"LEFT JOIN mv_a3_fx AS {join_def['name']} ON {join_def['on']}"
    )
    row = spark.sql(sql).first()
    assert row["completed_orders"] == 2
    assert row["net_brl"] is None, f"BR 100 + CAD 1000 sem taxa devolveu {row['net_brl']} em vez de NULL!"
    assert row["gross_brl"] is None, f"Gross Revenue (BRL) devolveu {row['gross_brl']} em vez de NULL!"


def test_a3_live_api_never_falls_back_to_fixed_5_and_demo_labels_example_rate():
    """No modo ao vivo, linha US sem netBrl deve devolver consolidatedBrl=null com motivo (nunca USD=5.0). No demo, rótulo 'taxa de exemplo'."""
    for server_path in (PORTAL_SERVER, BI_SERVER):
        js = f"""
        import http from 'node:http';
        import {{ queryLocalParityMetricView, buildCurrencyAggregation }} from {json.dumps(server_path.as_uri())};

        const liveMissingUsBrl = buildCurrencyAggregation(
          [
            {{ country: 'BR', gross: 100, net: 100, orders: 1, grossBrl: 100, netBrl: 100 }},
            {{ country: 'US', gross: 200, net: 200, orders: 1, grossBrl: undefined, netBrl: undefined }},
          ],
          null,
          0,
          {{ demoMode: false }}
        );

        const demoWithCad = queryLocalParityMetricView('ALL', 'ALL', null, '', '', [
          {{ order_date: '2026-01-10', order_year: 2026, country_code: 'BR', completed_orders: 1, gross_revenue: 100, net_revenue: 100 }},
          {{ order_date: '2026-01-10', order_year: 2026, country_code: 'CA', currency_code: 'CAD', completed_orders: 1, gross_revenue: 1000, net_revenue: 1000 }},
        ]);

        const demoNormal = queryLocalParityMetricView('ALL', 'ALL');
        console.log(JSON.stringify({{ liveMissingUsBrl, demoWithCad, demoNormal }}));
        """
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", js],
            cwd=str(REPO_ROOT),
            check=False,
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, f"{server_path.name} erro ao importar/executar buildCurrencyAggregation: {proc.stderr}"
        out = json.loads(proc.stdout)

        # Modo ao vivo com US sem valor BRL: NUNCA usar USD=5.0 fixo!
        assert out["liveMissingUsBrl"]["consolidatedBrl"] is None, (
            f"{server_path.name}: modo ao vivo usou taxa fixa quando US veio sem netBrl: {out['liveMissingUsBrl']['consolidatedBrl']}"
        )
        assert out["liveMissingUsBrl"].get("consolidatedBrlReason"), (
            f"{server_path.name}: faltou motivo (consolidatedBrlReason) quando consolidatedBrl é null"
        )

        # Demo com CAD sem taxa: consolidatedBrl deve ser null com motivo
        assert out["demoWithCad"]["consolidatedBrl"] is None
        assert out["demoWithCad"].get("consolidatedBrlReason")

        # Demo normal: usa taxa fixa SOMENTE em demoMode com rótulo explícito "taxa de exemplo"
        demo_cbrl = out["demoNormal"]["consolidatedBrl"]
        assert demo_cbrl is not None
        assert "taxa de exemplo" in str(demo_cbrl.get("fxSource", "")).lower(), (
            f"{server_path.name}: modo demo deve rotular 'taxa de exemplo' em fxSource: {demo_cbrl}"
        )
