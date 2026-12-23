"""Testes da esteira Power BI-as-Code (PBIP/TMDL/PBIR Gate, adição de KPI via código e migração HTML)."""

import json
import shutil
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load(name: str, rel_path: str):
    spec = spec_from_file_location(name, REPO_ROOT / rel_path)
    mod = module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_pbi_tmdl_gate_passes_on_reference_pbip():
    gate = _load("pbi_tmdl_gate", "scripts/pbi-tmdl-gate.py")
    res = gate.validate_pbip(REPO_ROOT / "bi" / "orders_executive", strict=True)
    assert res["ok"] is True, f"Findings inesperados: {res['findings']}"
    assert res["measures_count"] >= 6
    assert res["has_date_table"] is True
    assert res["pages_count"] >= 1


def test_pbi_tmdl_gate_blocks_dax_antipattern_and_broken_pbir(tmp_path: Path):
    gate = _load("pbi_tmdl_gate", "scripts/pbi-tmdl-gate.py")
    proj = tmp_path / "orders_executive"
    shutil.copytree(REPO_ROOT / "bi" / "orders_executive", proj)

    # 1. Injetar bare '/' em medida DAX
    tmdl = proj / "OrdersExecutive.SemanticModel" / "definition" / "tables" / "gold_orders_daily.tmdl"
    tmdl.write_text(
        tmdl.read_text(encoding="utf-8") + "\n\tmeasure 'Bad Ratio' = [Net Revenue] / [Gross Revenue]\n",
        encoding="utf-8",
    )
    # 2. Quebrar referência de medida em visual PBIR
    page = proj / "OrdersExecutive.Report" / "definition" / "pages" / "overview" / "page.json"
    pdata = json.loads(page.read_text(encoding="utf-8"))
    pdata["visuals"].append({"id": "kpi-broken", "type": "card", "title": "Quebrado", "measure": "Inexistente"})
    page.write_text(json.dumps(pdata), encoding="utf-8")

    res = gate.validate_pbip(proj, strict=True)
    assert res["ok"] is False
    rules = {f["rule"] for f in res["findings"]}
    assert "DAX_BARE_DIVIDE" in rules
    assert "PBIR_BROKEN_MEASURE_REF" in rules


def test_pbi_add_measure_via_code_without_desktop(tmp_path: Path):
    adder = _load("pbi_add_measure", "scripts/pbi-add-measure.py")
    proj = tmp_path / "orders_executive"
    shutil.copytree(REPO_ROOT / "bi" / "orders_executive", proj)

    res = adder.add_measure_and_card(
        project_dir=proj,
        table_file="gold_orders_daily.tmdl",
        measure_name="Discount Amount",
        dax_expression="[Gross Revenue] - [Net Revenue]",
        format_string="R$ #,##0.00",
        add_card_page="overview",
        card_title="Total de Descontos",
    )
    assert res["ok"] is True
    assert res["gate"]["measures_count"] >= 7
    assert res["card_added"] is not None


def test_pbi_to_html_migrates_pbip_and_generates_metric_view():
    migrator = _load("pbi_to_html", "scripts/pbi-to-html.py")
    res = migrator.migrate_pbip_to_web(REPO_ROOT, "bi/orders_executive")
    assert res["ok"] is True
    assert res["measures_extracted"] >= 6
    assert res["tables_extracted"] >= 2
    assert (REPO_ROOT / res["html_output"]).exists()
    assert (REPO_ROOT / res["metric_view_yaml"]).exists()
