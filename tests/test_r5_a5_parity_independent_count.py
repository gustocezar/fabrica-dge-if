"""Rodada 5 — A5 (TDD):
1. Conta independentemente as comparações executadas vs. puladas de `scripts/bi-e2e-reconciliation.py`
   a partir dos artefatos do repositório e reprova qualquer inflação (ex.: somar puladas ao total).
2. Teste de mutação explícito: ao somar `comparisons += 1` no ramo de comparações puladas, a verificação
   independente falha imediatamente.
3. Textos em `docs/DATA-GOVERNANCE-CATALOG.md` esclarecem que as 28 comparações BRL locais usam
   taxas de demonstração e avaliação da fórmula em Python (não execução ao vivo da Metric View no Databricks).
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
RECON_SCRIPT = REPO_ROOT / "scripts" / "bi-e2e-reconciliation.py"
REG_SCRIPT = REPO_ROOT / "scripts" / "pbi-regression.py"
CATALOG_MD = REPO_ROOT / "docs" / "DATA-GOVERNANCE-CATALOG.md"


def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def compute_independent_expected_counts(repo_root: Path) -> tuple[int, int, int]:
    """Recalcula independentemente (executed_total, skipped_total, brl_total) a partir dos artefatos."""
    reg = _load_mod(repo_root / "scripts" / "pbi-regression.py", "pbi_reg_indep")
    recon = _load_mod(repo_root / "scripts" / "bi-e2e-reconciliation.py", "recon_indep")

    pbi_measures = reg._parse_tmdl_measures(repo_root / "bi" / "orders_executive_rebuilt")
    _, mv = recon._parse_uc_metric_view(
        repo_root / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql"
    )
    uc_measures = {m["name"]: m for m in mv.get("measures", [])}
    html_rows = recon._extract_html_fake_rows(repo_root / "docs" / "architecture" / "pbi-rebuilt-fake-demo.html")

    bi_proc = subprocess.run(
        ["node", str(repo_root / "apps" / "orders_bi_app" / "server" / "index.mjs"), "--smoke"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=True,
    )
    react_smoke = json.loads(bi_proc.stdout)

    brl_measures = [
        "Gross Revenue (BRL)",
        "Net Revenue (BRL)",
        "Discount Amount (BRL)",
        "Average Ticket (BRL)",
    ]

    executed = 0
    skipped = 0
    brl_executed = 0

    for _, flt in reg.SLICES:
        srows = [r for r in reg.REFERENCE_ROWS if all(r.get(k) == v for k, v in flt.items())]
        hrows = [r for r in html_rows if all(r.get(k) == v for k, v in flt.items())]
        hkpis = recon._eval_html_kpis(hrows)
        is_mixed = len({r["country_code"] for r in srows}) > 1

        for mname in sorted(pbi_measures):
            pbi_val = reg._eval_dax_measure(mname, pbi_measures, srows)
            if mname in uc_measures:
                if is_mixed and pbi_val is None:
                    skipped += 1
                else:
                    executed += 1
            if mname in hkpis:
                executed += 1

        for bm in brl_measures:
            if bm in uc_measures:
                executed += 1
                brl_executed += 1

    react_brl_keys = {
        "Gross Revenue (BRL)": "grossRevenue",
        "Net Revenue (BRL)": "netRevenue",
        "Discount Amount (BRL)": "discountAmount",
        "Average Ticket (BRL)": "averageTicket",
    }
    for bucket in (
        react_smoke["all"].get("consolidatedBrl") or {},
        react_smoke["br"].get("consolidatedBrl") or {},
    ):
        for bm, rkey in react_brl_keys.items():
            if bm in uc_measures and rkey in bucket:
                executed += 1
                brl_executed += 1

    # React native slices (each country in byCurrency + BR) x 6 measures
    react_native_slices = len(react_smoke["all"].get("byCurrency") or []) + 1
    executed += react_native_slices * 6

    # Portal BR+2026 spot check
    executed += 1

    return executed, skipped, brl_executed


def assert_independent_parity_counts(res: dict, repo_root: Path) -> None:
    expected_executed, expected_skipped, expected_brl = compute_independent_expected_counts(repo_root)
    assert res["total_comparisons"] == expected_executed, (
        f"total_comparisons ({res['total_comparisons']}) diverge da contagem independente "
        f"de comparações executadas ({expected_executed}); puladas={expected_skipped}"
    )
    assert res["skipped_comparisons_count"] == expected_skipped, (
        f"skipped_comparisons_count ({res['skipped_comparisons_count']}) diverge ({expected_skipped})"
    )
    assert res["brl_comparisons_count"] == expected_brl, (
        f"brl_comparisons_count ({res['brl_comparisons_count']}) diverge ({expected_brl})"
    )


def test_a5_independent_count_matches_reconciliation_output() -> None:
    recon = _load_mod(RECON_SCRIPT, "recon_r5_a5")
    res = recon.run_four_way_reconciliation(REPO_ROOT)
    assert res["ok"] is True, res
    assert_independent_parity_counts(res, REPO_ROOT)


def test_a5_mutation_readding_skipped_comparisons_fails_independent_check() -> None:
    """Prova de mutação: voltar a somar puladas em `comparisons` DEVE reprovar a auditoria independente."""
    original_src = RECON_SCRIPT.read_text(encoding="utf-8")
    target_snippet = "if is_mixed_slice and pbi_val is None:\n                    # A6: não somar comparações puladas em `comparisons` — contabilizar separadamente\n                    skipped_comparisons += 1"
    assert target_snippet in original_src, "Trecho de comparações puladas não encontrado em bi-e2e-reconciliation.py"
    mutated_src = original_src.replace(
        target_snippet,
        "if is_mixed_slice and pbi_val is None:\n                    skipped_comparisons += 1\n                    comparisons += 1  # MUTATION",
        1,
    )
    with tempfile.TemporaryDirectory() as tmp:
        mut_path = Path(tmp) / "bi-e2e-reconciliation.py"
        mut_path.write_text(mutated_src, encoding="utf-8")
        mut_mod = _load_mod(mut_path, "recon_mutated_r5_a5")
        mut_mod.SCRIPTS_DIR = REPO_ROOT / "scripts"
        mut_res = mut_mod.run_four_way_reconciliation(REPO_ROOT)

    with pytest.raises(AssertionError, match="diverge da contagem independente"):
        assert_independent_parity_counts(mut_res, REPO_ROOT)


def test_a5_catalog_clarifies_28_brl_comparisons_use_demo_fx_in_python() -> None:
    text = CATALOG_MD.read_text(encoding="utf-8").lower()
    assert "taxas de demonstração" in text or "taxas demo" in text, (
        "docs/DATA-GOVERNANCE-CATALOG.md deve esclarecer que as 28 comparações BRL locais usam taxas de demonstração"
    )
    assert "python" in text and ("fórmula" in text or "formula" in text), (
        "docs/DATA-GOVERNANCE-CATALOG.md deve esclarecer que as 28 comparações BRL locais avaliam a fórmula em Python (não execução ao vivo no Databricks)"
    )
