"""Rodada 3 — B9 & B11 (TDD): CI valida bundle nos 3 targets (dev/hml/prod) e documentação não traz 103 antigo nem 'aguardando confirmação'."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_b9_ci_validates_all_three_targets_dev_hml_prod():
    workflows = list((REPO_ROOT / ".github" / "workflows").glob("ci-*.yml"))
    assert workflows
    for wf in workflows:
        txt = wf.read_text(encoding="utf-8")
        assert "for target in dev hml prod" in txt or ("--target hml" in txt and "--target prod" in txt), (
            f"{wf.name} valida apenas dev; deve validar dev, hml e prod no bundle validate"
        )


def test_b11_docs_and_fx_normalization_have_no_stale_103_or_awaiting_confirmation():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    catalog = (REPO_ROOT / "docs" / "DATA-GOVERNANCE-CATALOG.md").read_text(encoding="utf-8")
    fx_py = (REPO_ROOT / "src" / "databricks_factory" / "metrics" / "fx_normalization.py").read_text(encoding="utf-8")

    assert "103 comparações" not in readme, "README.md ainda cita '103 comparações' em vez de 115"
    assert "103 comparações" not in catalog and "103 checks" not in catalog, (
        "docs/DATA-GOVERNANCE-CATALOG.md ainda cita 103 em vez de 115"
    )
    assert "aguardando confirmação" not in fx_py.lower(), (
        "fx_normalization.py ainda diz que a fonte FX aguarda confirmação"
    )
