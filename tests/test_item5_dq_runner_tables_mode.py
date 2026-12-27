"""Item 5 (TDD): dq_runner.py deve suportar --mode tables lendo Bronze/Silver/Gold/Quarentena, SLA 24h e falhar em divergência."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

from databricks_factory.quality import dq_runner

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = REPO_ROOT / "src" / "databricks_factory" / "contracts" / "orders_contract.yaml"
QUALITY_JOB_PATH = REPO_ROOT / "resources" / "orders_quality_job.job.yml"


def _make_fake_tables(
    *,
    gold_net: float = 330.0,
    quarantine_count: int = 0,
    silver_has_pii: bool = False,
    hours_old: float = 1.0,
):
    ingested_ts = (datetime.now(UTC) - timedelta(hours=hours_old)).isoformat()
    bronze = (
        [{"order_id": f"ORD-{i}", "_ingested_at": ingested_ts} for i in range(1, 4)]
        + [{"order_id": "ORD-1", "_ingested_at": ingested_ts} for _ in range(17 - quarantine_count)]
        + [{"order_id": f"BAD-{i}", "_ingested_at": ingested_ts} for i in range(quarantine_count)]
    )
    silver_cols = ["order_id", "customer_id", "customer_email_hash", "order_date", "updated_at", "currency", "status", "gross_amount", "discount_amount", "net_amount"]
    if silver_has_pii:
        silver_cols.append("customer_email")
    silver = [
        {"order_id": "ORD-1", "customer_id": "C1", "order_date": "2026-12-20", "currency": "BRL", "status": "COMPLETED", "gross_amount": 250.0, "discount_amount": 20.0, "net_amount": 230.0, "updated_at": ingested_ts, **({"customer_email": "x@y.com"} if silver_has_pii else {})},
        {"order_id": "ORD-2", "customer_id": "C2", "order_date": "2026-12-20", "currency": "BRL", "status": "COMPLETED", "gross_amount": 100.0, "discount_amount": 0.0, "net_amount": 100.0, "updated_at": ingested_ts, **({"customer_email": "z@y.com"} if silver_has_pii else {})},
        {"order_id": "ORD-3", "customer_id": "C3", "order_date": "2026-12-20", "currency": "BRL", "status": "CANCELLED", "gross_amount": 80.0, "discount_amount": 0.0, "net_amount": 80.0, "updated_at": ingested_ts, **({"customer_email": "w@y.com"} if silver_has_pii else {})},
    ]
    gold = [
        {"order_date": "2026-12-20", "currency": "BRL", "order_count": 2, "gross_revenue": 350.0, "net_revenue": gold_net},
    ]
    gold_bi = [
        {
            "order_date": "2026-12-20",
            "country_code": "BR",
            "currency_code": "BRL",
            "completed_orders": 2,
            "gross_revenue": 350.0,
            "net_revenue": gold_net,
            "fx_rate_date": "2026-12-20",
            "fx_rate_to_brl": 1.0,
            "fx_source": "NATIVE_BRL",
            "gross_revenue_brl": 350.0,
            "net_revenue_brl": gold_net,
        },
    ]
    quarantine = [{"order_id": f"BAD-{i}", "_quarantine_reason": "invalid_status:BAD"} for i in range(quarantine_count)]

    tables = {
        "prod_cat.prod_sch.bronze_orders_raw": {"columns": ["order_id", "_ingested_at"], "rows": bronze},
        "prod_cat.prod_sch.silver_orders_clean": {"columns": silver_cols, "rows": silver},
        "prod_cat.prod_sch.gold_daily_orders_revenue": {"columns": ["order_date", "currency", "order_count", "gross_revenue", "net_revenue"], "rows": gold},
        "prod_cat.prod_sch.gold_orders_daily": {
            "columns": ["order_date", "country_code", "currency_code", "completed_orders", "gross_revenue", "net_revenue", "fx_rate_date", "fx_rate_to_brl", "fx_source", "gross_revenue_brl", "net_revenue_brl"],
            "rows": gold_bi,
        },
        "prod_cat.prod_sch.silver_orders_quarantine": {"columns": ["order_id", "_quarantine_reason"], "rows": quarantine},
        "prod_cat.reference_fx.bcb_ptax_daily_rates": {"columns": ["rate_date", "currency_code", "rate_to_brl", "source_name"], "rows": []},
    }

    def _loader(fqn: str):
        assert fqn in tables, f"Tabela inesperada consultada: {fqn}"
        return tables[fqn]

    return _loader


def test_dq_runner_tables_mode_passes_when_tables_are_healthy():
    assert hasattr(dq_runner, "evaluate_tables_contract"), "dq_runner precisa implementar evaluate_tables_contract"
    res = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="prod_cat",
        schema="prod_sch",
        table_loader=_make_fake_tables(gold_net=330.0, quarantine_count=1, hours_old=2.0),
    )
    assert res["passed"] is True
    assert res["mode"] == "tables"
    assert res["checks"]["silver_to_gold_reconciled"] is True
    assert res["checks"]["quarantine_within_threshold"] is True
    assert res["checks"]["no_raw_pii_in_silver_or_gold"] is True
    assert res["checks"]["freshness_within_sla_24h"] is True


def test_dq_runner_tables_mode_fails_when_gold_diverges_from_silver():
    res = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH,
        catalog="prod_cat",
        schema="prod_sch",
        table_loader=_make_fake_tables(gold_net=999.0),
    )
    assert res["passed"] is False
    assert res["checks"]["silver_to_gold_reconciled"] is False


def test_dq_runner_tables_mode_fails_on_quarantine_pii_and_sla_24h():
    res_q = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH, catalog="prod_cat", schema="prod_sch",
        table_loader=_make_fake_tables(quarantine_count=5),  # 5/20 = 25% > 5%
    )
    assert res_q["passed"] is False and res_q["checks"]["quarantine_within_threshold"] is False

    res_pii = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH, catalog="prod_cat", schema="prod_sch",
        table_loader=_make_fake_tables(silver_has_pii=True),
    )
    assert res_pii["passed"] is False and res_pii["checks"]["no_raw_pii_in_silver_or_gold"] is False

    res_sla = dq_runner.evaluate_tables_contract(
        CONTRACT_PATH, catalog="prod_cat", schema="prod_sch",
        table_loader=_make_fake_tables(hours_old=30.0),  # > 24h
    )
    assert res_sla["passed"] is False and res_sla["checks"]["freshness_within_sla_24h"] is False


def test_orders_quality_job_uses_tables_mode_with_catalog_and_schema():
    doc = yaml.safe_load(QUALITY_JOB_PATH.read_text(encoding="utf-8"))
    tasks = doc["resources"]["jobs"]["orders_medallion_orchestrator"]["tasks"]
    dq_task = next(t for t in tasks if t["task_key"] == "run_data_quality_gate")
    params = dq_task["spark_python_task"]["parameters"]
    assert "--mode" in params and params[params.index("--mode") + 1] == "tables"
    assert "--catalog" in params and params[params.index("--catalog") + 1] == "${var.catalog}"
    assert "--schema" in params and params[params.index("--schema") + 1] == "${var.schema}"
