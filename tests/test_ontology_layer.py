"""Testes da Camada de Ontologia de Negócio, W3C JSON-LD, Genie Readiness (100/100) e Resolução NL -> SQL."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_ontology():
    spec = importlib.util.spec_from_file_location("ontology_engine", REPO_ROOT / "scripts" / "ontology-engine.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_ontology_readiness_score_is_100_and_exports_valid():
    mod = _load_ontology()
    val = mod.validate_ontology_readiness(REPO_ROOT)
    assert val["ok"] is True
    assert val["genie_readiness_score"] == 100
    assert val["checks"]["glossary_100pct_metric_coverage"]["uc_measures_count"] == 9
    assert val["checks"]["glossary_100pct_metric_coverage"]["pbi_measures_count"] == 9

    jsonld = json.loads((REPO_ROOT / "ontology" / "orders_ontology.jsonld").read_text(encoding="utf-8"))
    assert jsonld["dbx:genieReadinessScore"] == 100
    assert len(jsonld["dbx:entities"]) >= 5

    genie = json.loads((REPO_ROOT / "ontology" / "genie_space_bundle.json").read_text(encoding="utf-8"))
    assert len(genie["certified_questions"]) >= 3


def test_ontology_nl_to_governed_measure_sql_resolver():
    mod = _load_ontology()
    res = mod.resolve_natural_language_query(REPO_ROOT, "Qual o faturamento líquido, desconto e margem no Brasil em 2026?")
    assert res["ok"] is True
    assert res["detected_filters"] == {"country_code": "BR", "order_year": 2026}
    sql = res["governed_sql"]
    assert "MEASURE(`Net Revenue`)" in sql
    assert "MEASURE(`Discount Amount`)" in sql
    assert "MEASURE(`Net Margin %`)" in sql
    assert "`Country Code` = 'BR'" in sql
    assert "`Order Year` = 2026" in sql
