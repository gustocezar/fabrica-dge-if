"""Item 4 (TDD): Pipeline SDP usa Auto CDC (order_id/updated_at), delega às funções DataFrame reais e quarentena inválidos."""

from __future__ import annotations

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SDP_PATH = REPO_ROOT / "src" / "databricks_factory" / "pipelines" / "orders_sdp.py"


def test_orders_sdp_declares_auto_cdc_dedup_quarantine_and_delegates_to_dataframe_functions():
    source = SDP_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)

    calls: list[tuple[str, dict[str, object]]] = []
    called_names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                called_names.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                fname = node.func.attr
                kwargs = {}
                for kw in node.keywords:
                    if kw.arg:
                        try:
                            kwargs[kw.arg] = ast.literal_eval(kw.value)
                        except (ValueError, SyntaxError):
                            kwargs[kw.arg] = ast.unparse(kw.value)
                calls.append((fname, kwargs))

    # 1. Auto CDC SCD Type 1 com keys=['order_id'] e sequence_by='updated_at'
    st_calls = [kw for name, kw in calls if name == "create_streaming_table" and kw.get("name") == "silver_orders_clean"]
    assert st_calls, "orders_sdp.py precisa chamar dp.create_streaming_table(name='silver_orders_clean', ...)"

    cdc_calls = [kw for name, kw in calls if name == "create_auto_cdc_flow" and kw.get("target") == "silver_orders_clean"]
    assert cdc_calls, "orders_sdp.py precisa chamar dp.create_auto_cdc_flow(target='silver_orders_clean', ...)"
    cdc = cdc_calls[0]
    assert cdc.get("keys") == ["order_id"], f"Auto CDC keys incorreto: {cdc}"
    assert cdc.get("sequence_by") == "updated_at", f"Auto CDC sequence_by incorreto: {cdc}"
    assert cdc.get("stored_as_scd_type", 1) in (1, "1")

    # 2. Tabela de quarentena declarada + delegação real às funções DataFrame testadas no PySpark local
    table_names = [kw.get("name") for name, kw in calls if name in ("table", "materialized_view", "temporary_view")]
    assert "silver_orders_quarantine" in table_names, f"Tabela de quarentena não declarada: {table_names}"
    for fn_name in (
        "build_silver_orders_validated",
        "build_silver_orders_quarantine",
        "build_silver_orders_valid_stream",
        "build_gold_daily_orders_revenue",
        "build_gold_orders_daily",
    ):
        assert fn_name in called_names, f"Decoradores @dp em orders_sdp.py devem delegar diretamente para {fn_name}()"
