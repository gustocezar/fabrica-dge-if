"""Testes da esteira Power BI-as-Code (PBIP/TMDL + Schema Oficial PBIR 2.15 + .pbit Studio)."""

import json
import shutil
import zipfile
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load(name: str, rel_path: str):
    spec = spec_from_file_location(name, REPO_ROOT / rel_path)
    mod = module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _make_synthetic_pbit(target: Path) -> Path:
    """Cria um .pbit PBIR moderno 100% sintético para testes sem dados reais."""
    schema = {
        "compatibilityLevel": 1606,
        "model": {
            "culture": "pt-BR",
            "tables": [
                {
                    "name": "dim_calendar",
                    "dataCategory": "Time",
                    "columns": [{"name": "order_date", "dataType": "dateTime", "sourceColumn": "order_date"}],
                    "partitions": [{"name": "dim_calendar", "mode": "import", "source": {"type": "m", "expression": "let x = 1 in x"}}],
                },
                {
                    "name": "fact_sales",
                    "columns": [{"name": "amount", "dataType": "double", "sourceColumn": "amount"}],
                    "measures": [
                        {"name": "Total Sales", "expression": "COALESCE(SUM(fact_sales[amount]), 0)", "formatString": "R$ #,##0.00"},
                        {"name": "Unused Helper", "expression": "COUNTROWS(fact_sales)", "formatString": "#,##0"},
                    ],
                    "partitions": [{"name": "fact_sales", "mode": "import", "source": {"type": "m", "expression": "let y = 2 in y"}}],
                },
            ],
            "relationships": [
                {"name": "rel_1", "fromTable": "fact_sales", "fromColumn": "order_date", "toTable": "dim_calendar", "toColumn": "order_date"}
            ],
        },
    }
    ct_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="json" ContentType=""/>'
        '<Override PartName="/DataModelSchema" ContentType=""/>'
        '<Override PartName="/SecurityBindings" ContentType=""/>'
        '</Types>'
    )
    pages_meta = {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json", "pageOrder": ["p01"], "activePageName": "p01"}
    page_json = {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json", "name": "p01", "displayName": "Home", "width": 1280, "height": 720}
    vis_json = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.15.0/schema.json",
        "name": "v01",
        "position": {"x": 20, "y": 20, "z": 1000, "width": 300, "height": 150, "tabOrder": 1000},
        "visual": {
            "visualType": "cardVisual",
            "query": {"queryState": {"Data": {"projections": [{"field": {"Measure": {"Expression": {"SourceRef": {"Entity": "fact_sales"}}, "Property": "Total Sales"}}}]}}},
        },
    }
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("DataModelSchema", json.dumps(schema).encode("utf-16-le"))
        z.writestr("SecurityBindings", b"dummy-signature")
        z.writestr("[Content_Types].xml", ct_xml.encode("utf-8"))
        z.writestr("Report/definition/pages/pages.json", json.dumps(pages_meta).encode("utf-8"))
        z.writestr("Report/definition/pages/p01/page.json", json.dumps(page_json).encode("utf-8"))
        z.writestr("Report/definition/pages/p01/visuals/v01/visual.json", json.dumps(vis_json).encode("utf-8"))
    return target


def test_pbi_tmdl_gate_passes_on_reference_pbip_pbir_215():
    gate = _load("pbi_tmdl_gate", "scripts/pbi-tmdl-gate.py")
    res = gate.validate_pbip(REPO_ROOT / "bi" / "orders_executive", strict=True)
    assert res["ok"] is True, f"Findings inesperados: {res['findings']}"
    assert res["measures_count"] >= 6
    assert res["has_date_table"] is True
    assert res["pages_count"] >= 1
    assert res["visuals_count"] >= 6
    assert res["measure_usage"].get("Net Revenue", 0) >= 2


def test_pbi_tmdl_gate_blocks_dax_antipattern_and_broken_pbir_visual(tmp_path: Path):
    gate = _load("pbi_tmdl_gate", "scripts/pbi-tmdl-gate.py")
    proj = tmp_path / "orders_executive"
    shutil.copytree(REPO_ROOT / "bi" / "orders_executive", proj)

    tmdl = proj / "OrdersExecutive.SemanticModel" / "definition" / "tables" / "gold_orders_daily.tmdl"
    tmdl.write_text(
        tmdl.read_text(encoding="utf-8") + "\n\tmeasure 'Bad Ratio' = [Net Revenue] / [Gross Revenue]\n",
        encoding="utf-8",
    )
    broken_vis = proj / "OrdersExecutive.Report" / "definition" / "pages" / "overview" / "visuals" / "broken01" / "visual.json"
    broken_vis.parent.mkdir(parents=True, exist_ok=True)
    broken_vis.write_text(
        json.dumps({
            "name": "broken01",
            "visual": {"visualType": "cardVisual", "query": {"queryState": {"Data": {"projections": [{"field": {"Measure": {"Expression": {"SourceRef": {"Entity": "gold_orders_daily"}}, "Property": "Inexistente"}}}]}}}},
        }),
        encoding="utf-8",
    )

    res = gate.validate_pbip(proj, strict=True)
    assert res["ok"] is False
    rules = {f["rule"] for f in res["findings"]}
    assert "DAX_BARE_DIVIDE" in rules
    assert "PBIR_BROKEN_MEASURE_REF" in rules


def test_pbi_add_measure_creates_official_pbir_visual_without_desktop(tmp_path: Path):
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
    assert res["card_added"] and res["card_added"].endswith("visual.json")
    assert (proj / res["card_added"]).exists()


def test_pbi_to_html_migrates_pbir_215_and_generates_metric_view():
    migrator = _load("pbi_to_html", "scripts/pbi-to-html.py")
    res = migrator.migrate_pbip_to_web(REPO_ROOT, "bi/orders_executive")
    assert res["ok"] is True
    assert res["measures_extracted"] >= 6
    assert res["cards_extracted"] >= 5
    assert (REPO_ROOT / res["html_output"]).exists()
    assert (REPO_ROOT / res["metric_view_yaml"]).exists()


def test_pbi_pbit_studio_end_to_end_anonymize_add_kpi_and_convert(tmp_path: Path):
    studio = _load("pbi_pbit_studio", "scripts/pbi-pbit-studio.py")
    gate = _load("pbi_tmdl_gate", "scripts/pbi-tmdl-gate.py")
    src = _make_synthetic_pbit(tmp_path / "sample.pbit")

    # 1. Inspect anonymized (no real names leaked)
    ins = studio.inspect_pbit(src, anonymize=True)
    assert ins["ok"] is True
    assert ins["counts"]["measures"] == 2
    assert ins["measures_used"] == 1
    assert "Total Sales" not in json.dumps(ins)

    # 2. Add KPI directly into .pbit and verify SecurityBindings cleaned
    mod_pbit = tmp_path / "sample_mod.pbit"
    add_res = studio.add_kpi_to_pbit(src, mod_pbit, "Sales Target", "DIVIDE([Total Sales] * 1.1, 1, 0)", "R$ #,##0.00")
    assert add_res["ok"] is True
    with zipfile.ZipFile(mod_pbit, "r") as z:
        assert "SecurityBindings" not in z.namelist()
        assert "SecurityBindings" not in z.read("[Content_Types].xml").decode("utf-8")

    # 3. Convert modified .pbit -> official PBIP and validate with strict gate
    pbip_dir = tmp_path / "exported_pbip"
    conv = studio.convert_pbit_to_pbip(mod_pbit, pbip_dir, "SalesDemo")
    assert conv["ok"] is True
    gate_res = gate.validate_pbip(pbip_dir, strict=True)
    assert gate_res["ok"] is True, f"Erros no PBIP exportado: {gate_res['findings']}"
    assert gate_res["measures_count"] == 3
    assert gate_res["pages_count"] == 2

    # 4. Package PBIP into clean delivery ZIP
    pkg = studio.package_pbip_zip(pbip_dir, tmp_path / "SalesDemo_PBIP.zip")
    assert pkg["ok"] is True and pkg["files_packed"] >= 8
