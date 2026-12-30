"""TDD Gate (DEM-009): valida o kit Windows corporativo sem shell (BaseContainer) e a sincronia da documentação v5.3.1."""

from __future__ import annotations

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_run_local_gates_ps1_exists_and_writes_gitignored_log():
    runner = REPO_ROOT / "scripts" / "run-local-gates.ps1"
    assert runner.is_file(), "scripts/run-local-gates.ps1 ausente"
    txt = runner.read_text(encoding="utf-8")
    assert ".tmp-last-run.log" in txt, "run-local-gates.ps1 deve gravar saída em .tmp-last-run.log"
    assert "pytest" in txt
    assert "validate-factory-spec.py" in txt
    assert "Tee-Object" in txt or "Out-File" in txt

    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "*.log" in gitignore, ".gitignore deve ignorar *.log para não commitar .tmp-last-run.log"


def test_setup_windows_ps1_matches_blueprint_version_and_mentions_runner():
    blueprint = yaml.safe_load((REPO_ROOT / "docs" / "spec" / "factory-blueprint.yaml").read_text(encoding="utf-8"))
    expected_version = str(blueprint["spec_version"])

    setup = (REPO_ROOT / "scripts" / "setup-windows.ps1").read_text(encoding="utf-8")
    assert f"v{expected_version}" in setup, f"setup-windows.ps1 deve exibir v{expected_version}"
    assert "v4.4.1" not in setup, "setup-windows.ps1 não deve manter banner legado v4.4.1"
    assert "run-local-gates.ps1" in setup, "setup-windows.ps1 deve instruir o uso de scripts\\run-local-gates.ps1"


def test_agents_and_playbook_document_basecontainer_noshell_fallback_and_structured_waiver():
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "BaseContainer" in agents, "AGENTS.md deve documentar o fallback para bloqueio BaseContainer no Windows"
    assert ".tmp-last-run.log" in agents
    assert "run-local-gates.ps1" in agents

    playbook = (REPO_ROOT / "docs" / "USER-PLAYBOOK.md").read_text(encoding="utf-8")
    assert "BaseContainer" in playbook, "USER-PLAYBOOK.md deve documentar operação sem shell (BaseContainer)"
    assert "run-local-gates.ps1" in playbook
    assert ".tmp-last-run.log" in playbook
    assert "FLOW-WAIVER-FILE: docs/flow-waivers/" in playbook, (
        "USER-PLAYBOOK.md deve documentar FLOW-WAIVER-FILE estruturado (B1), não o formato solto antigo"
    )
    assert "FLOW-WAIVER: <motivo>" not in playbook


def test_readme_does_not_cite_stale_187_or_189_test_counts():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "187 testes Pytest" not in readme, "README.md contém contagem defasada (187 testes)"
    assert "189 testes Pytest" not in readme, "README.md contém contagem defasada (189 testes)"
    assert "240+ testes Pytest" in readme or "243+" in readme or "249+" in readme
