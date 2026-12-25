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
        zf.writestr("Report/StaticResources/SharedResources/BaseThemes/CorpTheme.json", json.dumps({
            "name": "CorpBlue",
            "dataColors": ["#0f4c81", "#00a896", "#f4a261"],
            "background": "#fcfdff",
            "foreground": "#0b192c",
            "tableAccent": "#0f4c81",
        }))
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


def test_all_four_web_templates_html_and_react(tmp_path: Path):
    eng = _load_engine()
    for style in ("mirror", "executive-clean", "operational-drilldown", "dark-databricks"):
        h = eng.generate_web_template(style=style, fmt="html", title="Teste BI")
        assert h["ok"] is True and "<html" in h["content"] and "Teste BI" in h["content"]
        r = eng.generate_web_template(style=style, fmt="react", title="Teste BI")
        if style == "mirror":
            assert h["positioned_canvas"] is True and h["pages_count"] == 2 and h["visuals_count"] == 16
            assert "position: absolute" in h["content"]
            assert r["ok"] is True and "export function PowerBiCanvasMirror" in r["content"] and "PBI_PAGES" in r["content"]
        else:
            assert r["ok"] is True and "export function OrdersExecutiveDashboard" in r["content"]

    # Espelho posicionado diretamente a partir de .pbix sintético com tema real + Ground Truth SSAS
    pbix = tmp_path / "mirror_src.pbix"
    _make_synthetic_pbix(pbix)
    gt = {
        "filter_context": {"date_start": "2026-01-01", "date_end": "2026-11-11"},
        "metrics": {"Receita Total": 987654},
        "rows": [{"Pais": "BR", "Receita Total": 600000}, {"Pais": "US", "Receita Total": 387654}],
    }
    mh = eng.generate_web_template(style="mirror", fmt="html", title="PBIX Espelho", source_path=pbix, ground_truth=gt)
    assert mh["ok"] is True and mh["positioned_canvas"] is True and mh["uses_real_ground_truth"] is True
    assert mh["theme_name"] == "CorpBlue" and "#0f4c81" in mh["content"]
    assert "GROUND TRUTH REAL (SSAS/XMLA)" in mh["content"] and "987654" in mh["content"]
    assert "2026-01-01" in mh["content"] and "2026-11-11" in mh["content"]
    assert (REPO_ROOT / "scripts" / "setup-windows.ps1").exists()


def test_dax_homologator_probe_and_filter_context_mismatch_guard():
    spec = importlib.util.spec_from_file_location("pbi_dax_homologator", REPO_ROOT / "scripts" / "pbi-dax-homologator.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    probe = mod.generate_windows_ssas_probe(
        measures=["Net Revenue", "Net Margin %"],
        date_start="2026-01-01",
        date_end="2026-11-11",
    )
    assert probe["ok"] is True
    assert "DATE(2026, 1, 1)" in probe["dax_query"] and "DATE(2026, 11, 11)" in probe["dax_query"]
    assert "msmdsrv.port.txt" in probe["windows_powershell_script"]

    # Deve BLOQUEAR quando origem usa 2026-01-01..2026-11-11 e destino está sem filtro (ALL)
    mismatch = mod.compare_origin_and_target(
        origin={"filter_context": {"date_start": "2026-01-01", "date_end": "2026-11-11"}, "metrics": {"Net Revenue": 1000}},
        target={"filter_context": {"date_start": "ALL", "date_end": "ALL"}, "metrics": {"Net Revenue": 1500}},
    )
    assert mismatch["ok"] is False and mismatch["error_code"] == "FILTER_CONTEXT_MISMATCH"

    # Deve APROVAR com 0.0% diff quando ambos compartilham o mesmo período
    matched = mod.compare_origin_and_target(
        origin={"filter_context": {"date_start": "2026-01-01", "date_end": "2026-11-11"}, "metrics": {"Net Revenue": 1000, "Net Margin %": 0.899}},
        target={"filter_context": {"date_start": "2026-01-01", "date_end": "2026-11-11"}, "metrics": {"Net Revenue": 1000, "Net Margin %": 0.899}},
    )
    assert matched["ok"] is True and matched["max_diff_pct"] == 0.0 and matched["filter_context_matched"] is True


def test_pbixray_full_extraction_capabilities_rls_and_dax_columns_tables(tmp_path: Path, monkeypatch):
    eng = _load_engine()
    caps = eng.get_engine_capabilities()
    assert caps["ok"] is True
    assert caps["pbixray_installed"] is True
    assert caps["supported_inputs"]["pbix_binary"]["full_vertipaq_dax"] is True
    assert caps["supported_inputs"]["pbit_template"]["lossless"] is True

    # Valida a extração completa via PBIXRay (dax_measures, dax_columns, dax_tables, power_query, rls, relationships)
    import pandas as pd

    class _FakePBIXRay:
        def __init__(self, _path: str):
            self.closed = False
            self.schema = pd.DataFrame([
                {"TableName": "Vendas", "ColumnName": "Valor", "PandasDataType": "float64"},
                {"TableName": "Vendas", "ColumnName": "Pais", "PandasDataType": "string"},
            ])
            self.dax_measures = pd.DataFrame([
                {"TableName": "Vendas", "Name": "Receita Total", "Expression": "SUM(Vendas[Valor])", "DisplayFolder": "Financeiro", "Description": "Receita"},
            ])
            self.dax_columns = pd.DataFrame([
                {"TableName": "Vendas", "ColumnName": "Faixa Valor", "Expression": 'IF(Vendas[Valor] > 100, "Alto", "Baixo")'},
            ])
            self.dax_tables = pd.DataFrame([
                {"TableName": "Calendario", "Expression": "CALENDARAUTO()"},
            ])
            self.relationships = pd.DataFrame([
                {"FromTableName": "Vendas", "FromColumnName": "Data", "ToTableName": "Calendario", "ToColumnName": "Date", "IsActive": True},
            ])
            self.power_query = pd.DataFrame([
                {"TableName": "Vendas", "Expression": 'let Source = Databricks.Catalogs("host") in Source'},
            ])
            self.rls = pd.DataFrame([
                {"TableName": "Vendas", "RoleName": "RegionalBR", "RoleDescription": "Somente BR", "FilterExpression": '[Pais] = "BR"', "State": "Ready"},
            ])

        def close(self):
            self.closed = True

    import pbixray as _pbixray_mod
    monkeypatch.setattr(_pbixray_mod, "PBIXRay", _FakePBIXRay)

    pbix = tmp_path / "full_vertipaq_mock.pbix"
    out_zip = tmp_path / "full_vertipaq_pbip.zip"
    _make_synthetic_pbix(pbix)

    ex = eng.extract_universal_to_tmdl(pbix, out_zip=out_zip, anonymize=False)
    assert ex["ok"] is True
    assert ex["extraction_mode"] == "pbix-pbixray-full-tmdl"
    assert ex["counts"]["measures"] == 1
    assert ex["counts"]["calculated_columns"] == 1
    assert ex["counts"]["calculated_tables"] == 1
    assert ex["counts"]["rls_roles"] == 1
    assert ex["counts"]["relationships"] == 1
    with zipfile.ZipFile(out_zip, "r") as zf:
        names = set(zf.namelist())
        assert any(n.endswith("roles/RegionalBR.tmdl") for n in names)
        vendas_tmdl = next(zf.read(n).decode("utf-8") for n in names if n.endswith("tables/Vendas.tmdl"))
        cal_tmdl = next(zf.read(n).decode("utf-8") for n in names if n.endswith("tables/Calendario.tmdl"))
        assert "measure 'Receita Total' = SUM(Vendas[Valor])" in vendas_tmdl
        assert "displayFolder: Financeiro" in vendas_tmdl
        assert "column 'Faixa Valor' = IF(Vendas[Valor] > 100" in vendas_tmdl
        assert "partition Calendario = calculated" in cal_tmdl
        assert "CALENDARAUTO()" in cal_tmdl
