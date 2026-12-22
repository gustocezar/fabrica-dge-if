"""Deterministic L2 tests for Weekly Status Generator and Azure DevOps Card Linker."""

import importlib.util
import json
from pathlib import Path
import shutil


def _load_script(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_weekly_status_generator_produces_tech_and_exec_reports() -> None:
    mod = _load_script("gen_weekly", Path("scripts/generate-weekly-status.py"))
    data = mod.collect_weekly_data(Path("."), days=30)
    md = mod.render_technical_markdown(data)
    html_out = mod.render_executive_html(data)

    assert "Status Semanal Técnico" in md
    assert "briefspec:checkpoint:v1" in md
    assert "STATUS SEMANAL EXECUTIVO" in html_out
    assert "FinOps" in html_out


def test_ado_link_sync_links_parent_and_task_id_in_temp_copy(tmp_path: Path) -> None:
    mod = _load_script("ado_link", Path("scripts/ado-link-sync.py"))
    graph_dst = tmp_path / "graph.json"
    sync_dst = tmp_path / "ado.json"
    shutil.copy("delivery-graph/graph.json", graph_dst)
    shutil.copy("delivery-graph/sync/ado.json", sync_dst)

    res = mod.link_ado_items(
        sync_path=sync_dst,
        graph_path=graph_dst,
        parent_id="8421",
        links={"NODE-001": "9001"},
        org="my-org",
        project="my-proj",
    )
    assert res["ok"] is True
    assert res["parent_work_item_id"] == "8421"

    saved_sync = json.loads(sync_dst.read_text(encoding="utf-8"))
    assert saved_sync["nodes"]["NODE-001"]["ado_task_id"] == "9001"
    assert saved_sync["nodes"]["NODE-001"]["action"] == "update"
    assert saved_sync["nodes"]["NODE-001"]["parent_work_item_id"] == "8421"
