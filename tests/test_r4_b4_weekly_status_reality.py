"""Rodada 4 — B4 (TDD):
scripts/generate-weekly-status.py deve:
  - ler tasks/_state.yaml no EDD (nunca mostrar 0/0 nós quando existem Task-Specs);
  - calcular dinamicamente o próximo marco (nunca texto fixo 'Conectar warehouse_id e aprovar deploy em dev');
  - detectar e reportar commits recentes sem ID de demanda/tarefa como pendência de governança.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "generate-weekly-status.py"


def _load_mod():
    spec = importlib.util.spec_from_file_location("generate_weekly_status_r4", SCRIPT_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_b4_weekly_status_reads_real_nodes_or_edd_tasks_and_computes_dynamic_milestone():
    mod = _load_mod()
    data = mod.collect_weekly_data(REPO_ROOT, days=7)
    assert len(data["nodes"]) > 0, "Status semanal deve ler nós (DGE) ou tasks/_state.yaml (EDD) — nunca 0/0!"
    assert data.get("next_milestone"), "next_milestone dinâmico ausente"
    assert "untracked_commits" in data, "untracked_commits deve ser reportado para commits sem demanda/tarefa"

    html = mod.render_executive_html(data)
    md = mod.render_technical_markdown(data)
    assert "Conectar <code>warehouse_id</code> e aprovar deploy em <code>dev</code>" not in html, (
        "Slide executivo ainda contém o marco fixo antigo já concluído"
    )
    assert "Commits sem demanda/tarefa" in md or "pendência" in md.lower()


def test_b4_weekly_status_reads_tasks_state_yaml_in_edd_repo(tmp_path: Path):
    mod = _load_mod()
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir(parents=True)
    (tasks_dir / "_state.yaml").write_text(
        "schema_version: 1\n"
        "tasks:\n"
        "- id: T-20261226-a\n"
        "  path: tasks/T-20261226-a.md\n"
        "  status: ready\n"
        "- id: T-20261226-b\n"
        "  path: tasks/done/T-20261226-b.md\n"
        "  status: done\n",
        encoding="utf-8",
    )
    data = mod.collect_weekly_data(tmp_path, days=7)
    assert data["work_source"] == "edd-task-spec"
    assert len(data["nodes"]) == 2
    assert len(data["done_nodes"]) == 1
    assert len(data["active_nodes"]) == 1
    assert data["completion_pct"] == 50
