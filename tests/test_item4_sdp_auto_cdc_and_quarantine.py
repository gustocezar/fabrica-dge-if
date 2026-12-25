"""Item 4 (TDD): orders_sdp.py deve usar Auto CDC (order_id / updated_at), validar todas as regras e gravar quarentena."""

from __future__ import annotations

import ast
from pathlib import Path

from databricks_factory.transformations.orders_medallion import (
    aggregate_silver_to_gold,
    transform_bronze_to_silver,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SDP_PATH = REPO_ROOT / "src" / "databricks_factory" / "pipelines" / "orders_sdp.py"


def test_orders_sdp_declares_auto_cdc_dedup_and_quarantine_table():
    source = SDP_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)

    calls: list[tuple[str, dict[str, object]]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            fname = node.func.attr
            kwargs = {}
            for kw in node.keywords:
                if kw.arg:
                    try:
                        kwargs[kw.arg] = ast.literal_eval(kw.value)
                    except (ValueError, SyntaxError):
                        kwargs[kw.arg] = ast.unparse(kw.value)
            calls.append((fname, kwargs))

    # 1. Deve criar streaming table silver_orders_clean + fluxo create_auto_cdc_flow(keys=['order_id'], sequence_by='updated_at')
    st_calls = [kw for name, kw in calls if name == "create_streaming_table" and kw.get("name") == "silver_orders_clean"]
    assert st_calls, "orders_sdp.py precisa chamar dp.create_streaming_table(name='silver_orders_clean', ...)"

    cdc_calls = [kw for name, kw in calls if name == "create_auto_cdc_flow" and kw.get("target") == "silver_orders_clean"]
    assert cdc_calls, "orders_sdp.py precisa chamar dp.create_auto_cdc_flow(target='silver_orders_clean', ...)"
    cdc = cdc_calls[0]
    assert cdc.get("keys") == ["order_id"], f"Auto CDC keys incorreto: {cdc}"
    assert cdc.get("sequence_by") == "updated_at", f"Auto CDC sequence_by incorreto: {cdc}"
    assert cdc.get("stored_as_scd_type", 1) in (1, "1")

    # 2. Deve declarar tabela de quarentena com coluna de motivo _quarantine_reason
    q_tables = [kw for name, kw in calls if name == "table" and kw.get("name") == "silver_orders_quarantine"]
    assert q_tables, "orders_sdp.py precisa declarar tabela silver_orders_quarantine"
    assert "_quarantine_reason" in source, "orders_sdp.py precisa gravar o motivo em _quarantine_reason"


def test_orders_sdp_validation_rules_match_python_orders_medallion_equivalently():
    import importlib.util

    spec = importlib.util.spec_from_file_location("orders_sdp_mod", SDP_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    # Deve expor a lista canônica de regras SQL/Spark + validador equivalente para conferência local
    assert hasattr(mod, "SILVER_VALIDATION_RULES"), "orders_sdp.py deve declarar SILVER_VALIDATION_RULES"
    expected_rule_names = {
        "missing_order_id",
        "missing_customer_id",
        "missing_currency",
        "invalid_status",
        "negative_net_amount",
        "invalid_order_date",
        "non_numeric_amount",
    }
    assert expected_rule_names.issubset(set(mod.SILVER_VALIDATION_RULES.keys())), (
        f"Regras faltantes no SDP: {expected_rule_names - set(mod.SILVER_VALIDATION_RULES.keys())}"
    )

    # Lote de teste com duplicados, reenvio fora de ordem, e todos os tipos de erro de quarentena
    batch = [
        {"order_id": "ORD-1", "customer_id": "C1", "customer_email": "a@x.com", "order_date": "2026-01-10", "updated_at": "2026-01-10T10:00:00Z", "currency": "brl", "status": "completed", "gross_amount": 200.0, "discount_amount": 20.0},
        {"order_id": "ORD-1", "customer_id": "C1", "customer_email": "a@x.com", "order_date": "2026-01-10", "updated_at": "2026-01-10T12:00:00Z", "currency": "BRL", "status": "COMPLETED", "gross_amount": 200.0, "discount_amount": 10.0},
        # Reenvio idêntico do mais antigo (não pode sobrescrever o de 12h nem duplicar na Gold)
        {"order_id": "ORD-1", "customer_id": "C1", "customer_email": "a@x.com", "order_date": "2026-01-10", "updated_at": "2026-01-10T10:00:00Z", "currency": "brl", "status": "completed", "gross_amount": 200.0, "discount_amount": 20.0},
        {"order_id": "", "customer_id": "C2", "customer_email": "b@x.com", "order_date": "2026-01-10", "updated_at": "2026-01-10T11:00:00Z", "currency": "USD", "status": "COMPLETED", "gross_amount": 100.0, "discount_amount": 0.0},
        {"order_id": "ORD-3", "customer_id": "", "customer_email": "c@x.com", "order_date": "2026-01-10", "updated_at": "2026-01-10T11:00:00Z", "currency": "USD", "status": "COMPLETED", "gross_amount": 100.0, "discount_amount": 0.0},
        {"order_id": "ORD-4", "customer_id": "C4", "customer_email": "d@x.com", "order_date": "2026-01-10", "updated_at": "2026-01-10T11:00:00Z", "currency": "", "status": "COMPLETED", "gross_amount": 100.0, "discount_amount": 0.0},
        {"order_id": "ORD-5", "customer_id": "C5", "customer_email": "e@x.com", "order_date": "not-a-date", "updated_at": "2026-01-10T11:00:00Z", "currency": "BRL", "status": "COMPLETED", "gross_amount": 100.0, "discount_amount": 0.0},
        {"order_id": "ORD-6", "customer_id": "C6", "customer_email": "f@x.com", "order_date": "2026-01-10", "updated_at": "2026-01-10T11:00:00Z", "currency": "BRL", "status": "BOGUS", "gross_amount": 100.0, "discount_amount": 0.0},
        {"order_id": "ORD-7", "customer_id": "C7", "customer_email": "g@x.com", "order_date": "2026-01-10", "updated_at": "2026-01-10T11:00:00Z", "currency": "BRL", "status": "COMPLETED", "gross_amount": 50.0, "discount_amount": 60.0},
        {"order_id": "ORD-8", "customer_id": "C8", "customer_email": "h@x.com", "order_date": "2026-01-10", "updated_at": "2026-01-10T11:00:00Z", "currency": "BRL", "status": "COMPLETED", "gross_amount": "abc", "discount_amount": 0.0},
    ]

    py_split = transform_bronze_to_silver(batch)
    py_gold = aggregate_silver_to_gold(py_split.valid_records)

    sdp_res = mod.simulate_sdp_pipeline(batch)
    assert sdp_res["silver_orders_clean"] == py_split.valid_records
    assert len(sdp_res["silver_orders_quarantine"]) == len(py_split.quarantined_records) == 7
    assert [r["_quarantine_reason"] for r in sdp_res["silver_orders_quarantine"]] == [
        r["_quarantine_reason"] for r in py_split.quarantined_records
    ]
    assert sdp_res["gold_daily_orders_revenue"] == py_gold
    # Reenvio completo do lote não pode alterar Gold
    sdp_replay = mod.simulate_sdp_pipeline(batch + batch)
    assert sdp_replay["gold_daily_orders_revenue"] == py_gold
