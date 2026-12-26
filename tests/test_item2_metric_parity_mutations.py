"""Item 2 (TDD): metric_parity.py e _eval_uc_measure devem avaliar expressões reais e detectar mutações."""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _clone_minimal_repo(tmp_path: Path) -> Path:
    dst = tmp_path / "repo"
    for rel in (
        "bi/orders_executive",
        "src/databricks_factory/metrics/orders_executive.metric_view.sql",
        "scripts/pbi-regression.py",
        "scripts/bi-e2e-reconciliation.py",
        ".agents/skills/powerbi-reverse-engineer/scripts/extract_model_semantics.py",
    ):
        src_p = REPO_ROOT / rel
        dst_p = dst / rel
        if src_p.is_dir():
            shutil.copytree(src_p, dst_p)
        else:
            dst_p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_p, dst_p)
    return dst


def test_mutation_1_swapped_dax_measure_must_fail_parity(tmp_path: Path):
    repo = _clone_minimal_repo(tmp_path)
    tmdl = repo / "bi/orders_executive/OrdersExecutive.SemanticModel/definition/tables/gold_orders_daily.tmdl"
    orig = tmdl.read_text(encoding="utf-8")
    mutated = orig.replace(
        "measure 'Net Revenue' = COALESCE(SUM(gold_orders_daily[net_revenue]), 0)",
        "measure 'Net Revenue' = COALESCE(SUM(gold_orders_daily[gross_revenue]), 0)",
    )
    assert mutated != orig
    tmdl.write_text(mutated, encoding="utf-8")

    mp = _load_mod(REPO_ROOT / "src/databricks_factory/metrics/metric_parity.py", "metric_parity_m1")
    res = mp.run_parity_check(repo)
    assert res["passed"] is False, f"Mutação no DAX (net_revenue -> gross_revenue) não foi detectada! res={res}"


def test_mutation_2_swapped_uc_metric_view_measure_must_fail_parity(tmp_path: Path):
    repo = _clone_minimal_repo(tmp_path)
    sql = repo / "src/databricks_factory/metrics/orders_executive.metric_view.sql"
    orig = sql.read_text(encoding="utf-8")
    mutated = orig.replace(
        '    - name: Net Revenue\n      expr: "COALESCE(SUM(source.net_revenue), 0)"',
        '    - name: Net Revenue\n      expr: "COALESCE(SUM(source.gross_revenue), 0)"',
    )
    assert mutated != orig
    sql.write_text(mutated, encoding="utf-8")

    mp = _load_mod(REPO_ROOT / "src/databricks_factory/metrics/metric_parity.py", "metric_parity_m2")
    res = mp.run_parity_check(repo)
    assert res["passed"] is False, f"Mutação na Metric View (net_revenue -> gross_revenue) não foi detectada! res={res}"


def test_mutation_3_swapped_uc_window_range_must_fail_parity(tmp_path: Path):
    repo = _clone_minimal_repo(tmp_path)
    sql = repo / "src/databricks_factory/metrics/orders_executive.metric_view.sql"
    orig = sql.read_text(encoding="utf-8")
    mutated = orig.replace("range: cumulative", "range: trailing 1 day")
    assert mutated != orig
    sql.write_text(mutated, encoding="utf-8")

    mp = _load_mod(REPO_ROOT / "src/databricks_factory/metrics/metric_parity.py", "metric_parity_m3")
    res = mp.run_parity_check(repo)
    assert res["passed"] is False, f"Mutação na window (cumulative -> trailing 1 day) não foi detectada! res={res}"
