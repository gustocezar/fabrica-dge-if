"""Rodada 3 — B4 (TDD): pacote da Genie e JSON-LD devem incluir medidas BRL, instrução anti-soma multi-moeda e o validador deve falhar em drift."""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_ontology_engine():
    spec = importlib.util.spec_from_file_location("ontology_engine_b4", REPO_ROOT / "scripts" / "ontology-engine.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_b4_genie_bundle_and_jsonld_contain_brl_measures_and_multicurrency_rule():
    bundle = json.loads((REPO_ROOT / "ontology" / "genie_space_bundle.json").read_text(encoding="utf-8"))
    jsonld = json.loads((REPO_ROOT / "ontology" / "orders_ontology.jsonld").read_text(encoding="utf-8"))

    syns = bundle.get("synonym_dictionary") or {}
    for m in ("Gross Revenue (BRL)", "Net Revenue (BRL)", "Discount Amount (BRL)", "Average Ticket (BRL)"):
        assert m in syns, f"Medida '{m}' ausente em ontology/genie_space_bundle.json"

    gloss_names = {g["metric"] for g in (jsonld.get("dbx:businessGlossary") or [])}
    for m in ("Gross Revenue (BRL)", "Net Revenue (BRL)", "Discount Amount (BRL)", "Average Ticket (BRL)"):
        assert m in gloss_names, f"Medida '{m}' ausente em ontology/orders_ontology.jsonld"

    instructions_txt = " ".join(bundle.get("general_instructions") or []).lower()
    assert "moedas nativas" in instructions_txt or "moedas distintas" in instructions_txt, (
        "genie_space_bundle.json precisa instruir a Genie a nunca somar moedas nativas distintas"
    )


def test_b4_ontology_validator_fails_when_exported_artifacts_drift(tmp_path: Path):
    """Se genie_space_bundle.json ou orders_ontology.jsonld divergir do export, validate deve reprovar (ok=False)."""
    clone = tmp_path / "repo"
    for rel in (
        "ontology",
        "bi/orders_executive_rebuilt",
        "src/databricks_factory/metrics/orders_executive.metric_view.sql",
        "docs/ONTOLOGY-AND-GENIE-READINESS.md",
    ):
        src = REPO_ROOT / rel
        dst = clone / rel
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    # Sabota genie_space_bundle.json (simulando artefato desatualizado)
    (clone / "ontology" / "genie_space_bundle.json").write_text('{"stale": true}\n', encoding="utf-8")

    eng = _load_ontology_engine()
    res = eng.validate_ontology_readiness(clone)
    assert res["ok"] is False, f"validate_ontology_readiness aprovou mesmo com genie_space_bundle.json desatualizado! res={res}"
