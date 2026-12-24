"""Tests for Universal Power BI Engine (.pbix/.pbit->TMDL, Create-From-Scratch, Layout-Lock, 4 Web Templates)."""

from __future__ import annotations

import importlib.util
import io
import json
import shutil
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ENGINE_PATH = REPO_ROOT / "scripts" / "pbi-universal-engine.py"


def _load_engine():
    spec = importlib.util.spec_from_file_location("pbi_universal_engine", ENGINE_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _make_synthetic_pbix(path: Path) -> None:
    """Cria um .pbix sintético válido (Report/Layout UTF-16LE + DataMashup M + DataModel stub)."""
    layout = {
        "id": 0,
        "filters": json.dumps([{"filter": {"Where": [{"Condition": {"Between": {"Lower": "datetime'2026-01-01T00:00:00'", "Upper": "datetime'2026-11-11T00:00:00'"}}}]}}]),
        "sections": [
            {
                "name": "ReportSection1",
                "displayName": "Visão Comercial",
                "width": 1280,
                "height": 720,
                "visualContainers": [
                    {
                        "x": 20,
                        "y": 20,
                        "z": 1000,
                        "width": 280,
                        "height": 140,
                        "config": json.dumps({
                            "name": "vis_kpi_01",
                            "singleVisual": {
                                "visualType": "card",
                                "prototypeQuery": {
                                    "From": [{"Name": "v", "Entity": "Vendas"}],
                                    "Select": [
                                        {"Measure": {"Expression": {"SourceRef": {"Source": "v"}}, "Property": "Receita Total"}},
                                        {"Column": {"Expression": {"SourceRef": {"Source": "v"}}, "Property": "Pais"}},
                                    ],
                                },
                            },
                        }),
                    }
                ],
            }
        ],
    }
    mashup_zip = io.BytesIO()
    with zipfile.ZipFile(mashup_zip, "w") as mz:
        mz.writestr("Formulas/Section1.m", 'section Section1;\nshared Vendas = let Source = Databricks.Catalogs("host") in Source;\n')
    mashup_bytes = b"\x00\x00\x00\x00" + mashup_zip.getvalue()

    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("Version", "1.28".encode("utf-16-le"))
        zf.writestr("Report/Layout", json.dumps(layout).encode("utf-16-le"))
        zf.writestr("DataMashup", mashup_bytes)
        zf.writestr("DataModel", b"XPRESS9_SYNTHETIC_STUB")


def test_create_from_scratch_and_extract_pbit_to_tmdl(tmp_path: Path):
    eng = _load_engine()
    out_dir = tmp_path / "created_pbip"
    out_zip = tmp_path / "created_pbip.zip"
    out_pbit = tmp_path / "created.pbit"

    res = eng.create_powerbi_from_scratch(
        {"project_name": "DemoCriadoCodigo", "table_name": "gold_orders_daily"},
        out_dir=out_dir,
        out_zip=out_zip,
        out_pbit=out_pbit,
    )
    assert res["ok"] is True
    assert res["strict_gate_passed"] is True
    assert res["measures_count"] == 4
    assert res["visuals_count"] >= 6
    assert out_zip.exists() and out_pbit.exists()

    # Extrair TMDL do .pbit recém-criado
    extracted_zip = tmp_path / "extracted_from_pbit.zip"
    ex = eng.extract_universal_to_tmdl(out_pbit, out_zip=extracted_zip, anonymize=False)
    assert ex["ok"] is True
    assert ex["extraction_mode"] == "pbit-lossless-datamodelschema"
    assert ex["counts"]["measures"] == 4
    assert ex["counts"]["pages"] == 1
    assert any(f.endswith("gold_orders_daily.tmdl") for f in ex["tmdl_files"])
    assert extracted_zip.exists()


def test_extract_pbix_layout_mashup_and_tmdl(tmp_path: Path):
    eng = _load_engine()
    pbix = tmp_path / "relatorio_usuario.pbix"
    out_zip = tmp_path / "pbix_extracted.zip"
    _make_synthetic_pbix(pbix)

    ex = eng.extract_universal_to_tmdl(pbix, out_zip=out_zip, anonymize=False)
    assert ex["ok"] is True
    assert ex["source_type"] == "pbix"
    assert ex["counts"]["pages"] == 1
    assert ex["counts"]["visuals"] == 1
    assert ex["counts"]["power_query_m"] == 1
    assert ex["counts"]["measures"] >= 1
    assert ex["filter_context"]["detected_date_start"] == "2026-01-01"
    assert ex["filter_context"]["detected_date_end"] == "2026-11-11"
    assert "2026-01-01" in (ex["filter_context"]["homologation_warning"] or "")
    assert out_zip.exists()
    with zipfile.ZipFile(out_zip, "r") as zf:
        tmdl_names = [n for n in zf.namelist() if n.endswith(".tmdl")]
        assert len(tmdl_names) >= 3


def test_edit_preserve_layout_lock(tmp_path: Path):
    eng = _load_engine()
    copy_dir = tmp_path / "orders_copy"
    shutil.copytree(REPO_ROOT / "bi" / "orders_executive", copy_dir)

    res = eng.edit_preserve_layout(
        project_dir=copy_dir,
        measure_name="KPI_Layout_Lock_Test",
        expression="DIVIDE([Net Revenue], [Gross Revenue], 0)",
        format_string="0.0%",
        add_visual=True,
        preserve_original_layout=True,
    )
    assert res["ok"] is True
    assert res["layout_lock_passed"] is True
    assert res["original_visuals_touched"] == 0
    assert res["original_visuals_removed"] == 0
    assert len(res["added_visuals"]) == 1


def test_reconciliation_with_explicit_date_window():
    spec = importlib.util.spec_from_file_location("bi_e2e_rec", REPO_ROOT / "scripts" / "bi-e2e-reconciliation.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    out = mod.run_four_way_reconciliation(REPO_ROOT, date_start="2026-01-01", date_end="2026-11-11")
    assert out["ok"] is True
    assert out["max_diff_pct"] == 0.0
    assert out["filter_context"]["date_start"] == "2026-01-01"
    assert out["filter_context"]["date_end"] == "2026-11-11"
    assert out["filter_context"]["filtered_rows_count"] == 5


def test_all_four_web_templates_html_and_react():
    eng = _load_engine()
    for style in ("mirror", "executive-clean", "operational-drilldown", "dark-databricks"):
        h = eng.generate_web_template(style=style, fmt="html", title="Teste BI")
        assert h["ok"] is True and "<html" in h["content"] and "Teste BI" in h["content"]
        r = eng.generate_web_template(style=style, fmt="react", title="Teste BI")
        assert r["ok"] is True and "export function OrdersExecutiveDashboard" in r["content"]
