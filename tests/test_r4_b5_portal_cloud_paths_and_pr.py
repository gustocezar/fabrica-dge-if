"""Rodada 4 — B5 (TDD):
Corrige caminhos do Portal no Databricks App e o comando de PR:
  1. `intake-inventory.py` aceita `--extra-dir` e o Portal passa `STATE_DIR/docs/raw_notes` quando externo.
  2. Nenhum `npx` sem `--no-install` no `apps/factory_portal/server/index.mjs`.
  3. Capacidades que exigem `node_modules/.bin/dge`, `whyloom`, `tests/` ou scripts de dev
     são reportadas em `capabilities`, retornam HTTP 501 quando indisponíveis na nuvem
     e desabilitam os botões correspondentes na UI com explicação clara.
  4. `POST /api/factory/propose-pr` gera `git add` com os arquivos realmente alterados
     (incluindo `src/`, `tests/`, `resources/`, `bi/`, `delivery-graph/`, `.intentwise/`, `tasks/`),
     sem hardcode de `git add docs/ apps/ ontology/`.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SERVER_JS = REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs"
PUBLIC_HTML = REPO_ROOT / "apps" / "factory_portal" / "public" / "index.html"
INTAKE_SCRIPT = REPO_ROOT / "scripts" / "intake-inventory.py"


def test_b5_intake_inventory_scans_extra_state_dir(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "docs" / "raw_notes").mkdir(parents=True)
    (repo / "docs" / "raw_notes" / "repo-note.md").write_text("# Repo note\n", encoding="utf-8")

    state_dir = tmp_path / "state"
    (state_dir / "docs" / "raw_notes").mkdir(parents=True)
    (state_dir / "docs" / "raw_notes" / "cloud-note.md").write_text("# Cloud note\n", encoding="utf-8")

    res = subprocess.run(
        [
            sys.executable,
            str(INTAKE_SCRIPT),
            "delta-brief",
            "--repo-root",
            str(repo),
            "--extra-dir",
            str(state_dir / "docs" / "raw_notes"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"intake-inventory --extra-dir falhou: {res.stderr}"
    payload = json.loads(res.stdout)
    delta_paths = [f["repo_path"] for f in payload["delta_files"]]
    assert any("cloud-note.md" in p for p in delta_paths), (
        f"Nota gravada em FACTORY_STATE_DIR não foi detectada no delta: {delta_paths}"
    )
    assert payload["counts"]["total_present"] == 2


def test_b5_portal_never_invokes_bare_npx_and_passes_extra_dir() -> None:
    src = SERVER_JS.read_text(encoding="utf-8")
    bare_npx = re.findall(r"\['npx',\s*\[\s*'dge'", src)
    assert not bare_npx, f"Encontrada chamada bare `npx dge` sem `--no-install`: {bare_npx}"
    assert "--no-install" in src, "Portal deve passar `--no-install` ao executar `npx`"
    assert "--extra-dir" in src, "Portal deve passar `--extra-dir` ao `intake-inventory.py` quando STATE_DIR != REPO_ROOT"


def test_b5_portal_capabilities_detect_missing_cloud_deps_and_disable_ui(tmp_path: Path) -> None:
    fake_cloud_pkg = tmp_path / "cloud_app"
    (fake_cloud_pkg / "scripts").mkdir(parents=True)
    (fake_cloud_pkg / "scripts" / "intake-inventory.py").write_text("# stub\n", encoding="utf-8")

    node_code = f"""
import {{ detectActionCapabilities }} from {json.dumps(SERVER_JS.as_uri())};
const caps = detectActionCapabilities({json.dumps(str(fake_cloud_pkg))});
console.log(JSON.stringify(caps));
"""
    res = subprocess.run(["node", "--input-type=module", "-e", node_code], capture_output=True, text=True, check=False)
    assert res.returncode == 0, f"detectActionCapabilities ausente ou com erro: {res.stderr}"
    caps = json.loads(res.stdout)
    for unavailable in ("dge-validate", "whyloom-context", "pytest", "compound-refresh"):
        assert unavailable in caps, f"Ação {unavailable} ausente em capabilities"
        assert caps[unavailable]["available"] is False, (
            f"Em pacote cloud sem node_modules/.venv/tests, {unavailable} deveria estar indisponível"
        )
        assert caps[unavailable].get("reason"), f"Motivo explicativo ausente para {unavailable}"
    assert caps["intake-scan"]["available"] is True

    html_src = PUBLIC_HTML.read_text(encoding="utf-8")
    assert "applyActionCapabilities" in html_src or "capabilities" in html_src, (
        "UI do Portal deve desabilitar botões indisponíveis na nuvem com explicação"
    )


def test_b5_propose_pr_stages_real_changed_files_not_hardcoded_subset() -> None:
    src = SERVER_JS.read_text(encoding="utf-8")
    assert "git add docs/ apps/ ontology/" not in src, (
        "POST /api/factory/propose-pr ainda usa lista fixa `git add docs/ apps/ ontology/`"
    )

    node_code = f"""
import {{ buildProposePrCommand }} from {json.dumps(SERVER_JS.as_uri())};
const changed = [
  ' M src/databricks_factory/quality/dq_runner.py',
  '?? tests/test_new_gate.py',
  ' M resources/orders_quality_job.job.yml',
  ' M tasks/T-20261227-r4-b5-portal-cloud.md',
  'R  old_name.py -> bi/orders_executive/new_name.py',
];
const cmd = buildProposePrCommand('feat/r4', "feat: b5 test's quote", changed);
console.log(JSON.stringify({{ cmd }}));
"""
    res = subprocess.run(["node", "--input-type=module", "-e", node_code], capture_output=True, text=True, check=False)
    assert res.returncode == 0, f"buildProposePrCommand ausente ou falhou: {res.stderr}"
    cmd = json.loads(res.stdout)["cmd"]
    assert "src/databricks_factory/quality/dq_runner.py" in cmd
    assert "tests/test_new_gate.py" in cmd
    assert "resources/orders_quality_job.job.yml" in cmd
    assert "tasks/T-20261227-r4-b5-portal-cloud.md" in cmd
    assert "bi/orders_executive/new_name.py" in cmd
    assert "git add docs/ apps/ ontology/" not in cmd
