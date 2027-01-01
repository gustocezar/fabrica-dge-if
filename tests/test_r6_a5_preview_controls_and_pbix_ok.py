"""TDD tests for Rodada 6 A5: Wired preview HTML controls, no fake ALL/order_date/Total Geral 0,00, and honest ok:false on unreadable/invalid .pbix."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import zipfile
from datetime import date
from pathlib import Path

from databricks_factory.powerbi.interactive_filters import (
    DateRangeFilter,
    InteractiveFilterState,
    SlicerDefinition,
    render_interactive_filter_bar_html,
)
from databricks_factory.powerbi.matrix_pagination import (
    build_hierarchical_matrix,
    evaluate_data_readiness,
    render_matrix_html,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
ORCH_SCRIPT = REPO_ROOT / "scripts" / "pbi-migration-orchestrator.py"


def _load_orchestrator():
    spec = importlib.util.spec_from_file_location("pbi_orch_r6_a5", ORCH_SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_r6_a5_filter_bar_html_wires_real_event_listeners_for_slicers_dates_and_reset() -> None:
    state = InteractiveFilterState(
        slicers=[
            SlicerDefinition(slicer_id="s_reg", field="regiao", label="Região", options=["N", "S"]),
        ],
        date_filter=DateRangeFilter(
            field="dt_emissao",
            initial_start=date(2025, 6, 1),
            initial_end=date(2025, 6, 30),
        ),
    )
    snippet = render_interactive_filter_bar_html(state)
    assert "addEventListener('change'" in snippet or 'addEventListener("change"' in snippet
    assert "addEventListener('click'" in snippet or 'addEventListener("click"' in snippet
    assert "pbi-reset-filters" in snippet
    assert "pbi-date-start" in snippet
    assert "pbi-date-end" in snippet


def test_r6_a5_matrix_html_omits_total_geral_when_no_consulted_data(tmp_path: Path) -> None:
    readiness = evaluate_data_readiness(tmp_path / "missing_dados.json")
    html_out = render_matrix_html(
        build_hierarchical_matrix([], hierarchy_cols=["region"], value_cols=["net_amount"]),
        data_readiness=readiness,
    )
    assert "Total Geral" not in html_out, "Sem dados consultados não pode exibir 'Total Geral 0.00'"
    assert "0.00" not in html_out


def test_r6_a5_orchestrator_returns_ok_false_and_nonzero_exit_for_unreadable_pbix(tmp_path: Path) -> None:
    """A .pbix without DataModelSchema (binary DataModel only, 0 measures) MUST return ok:false and exit != 0."""
    pbix_path = tmp_path / "binary_only.pbix"
    with zipfile.ZipFile(pbix_path, "w") as zf:
        zf.writestr("DataModel", b"\x00\x01binary-vertipaq-placeholder")
        zf.writestr(
            "Report/Layout",
            json.dumps({"sections": [{"name": "p1", "displayName": "Página 1", "visualContainers": []}]}).encode(
                "utf-16-le"
            ),
        )

    out_dir = tmp_path / "out_pbix"
    proc = subprocess.run(
        [sys.executable, str(ORCH_SCRIPT), "--input", str(pbix_path), "--out-dir", str(out_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0, f"PBIX sem modelo legível (0 medidas) deve sair com código != 0: {proc.stdout}"
    report = json.loads((out_dir / "migration_readiness_report.json").read_text(encoding="utf-8"))
    assert report["ok"] is False
    assert report["failure_reasons"], "failure_reasons deve explicar por que ok=False"


def test_r6_a5_orchestrator_no_hardcoded_all_or_order_date_and_fails_on_invalid_reference(tmp_path: Path) -> None:
    pbit_path = tmp_path / "invalid_ref.pbit"
    schema = {
        "model": {
            "tables": [
                {
                    "name": "vendas",
                    "columns": [{"name": "uf"}, {"name": "valor"}],
                    "measures": [{"name": "Total", "expression": "SUM(vendas[valor])"}],
                }
            ],
            "relationships": [],
        }
    }
    layout = {
        "sections": [
            {
                "name": "p1",
                "displayName": "Visão Geral",
                "visualContainers": [
                    {
                        "config": json.dumps({
                            "name": "v1",
                            "singleVisual": {
                                "visualType": "slicer",
                                "prototypeQuery": {
                                    "From": [{"Name": "v", "Entity": "vendas"}],
                                    "Select": [
                                        {
                                            "Column": {
                                                "Expression": {"SourceRef": {"Source": "v"}},
                                                "Property": "coluna_inexistente",
                                            }
                                        }
                                    ],
                                },
                            },
                        })
                    }
                ],
            }
        ]
    }
    with zipfile.ZipFile(pbit_path, "w") as zf:
        zf.writestr("DataModelSchema", json.dumps(schema).encode("utf-16-le"))
        zf.writestr("Report/Layout", json.dumps(layout).encode("utf-16-le"))

    out_dir = tmp_path / "out_invalid_ref"
    orch = _load_orchestrator()
    report = orch.run_migration_pipeline(pbit_path, out_dir)
    assert report["ok"] is False, "Referência inválida no relatório deve resultar em ok=False"

    replica_html = (out_dir / "replica_preview.html").read_text(encoding="utf-8")
    assert 'data-filter-field="order_date"' not in replica_html, "Não pode inventar campo order_date"
    assert '<option value="ALL">ALL</option>' not in replica_html, "Não pode emitir slicer fake só com ALL"
    assert "Total Geral" not in replica_html, "Sem dados consultados não pode mostrar Total Geral 0.00"
