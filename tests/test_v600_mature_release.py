"""TDD Gate (DEM-025 / v6.0.0): Mature release synchronization across spec, audit, playbook, runbook, presentations, and Portal."""

from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

from databricks_factory.powerbi.preview_server import validate_utf8_no_mojibake

REPO_ROOT = Path(__file__).resolve().parents[1]
ARCH_DIR = REPO_ROOT / "docs" / "architecture"
PARENT_APRES = REPO_ROOT.parent / "apresentacoes"


def test_v600_blueprint_version_and_registered_operational_scripts() -> None:
    bp = yaml.safe_load((REPO_ROOT / "docs" / "spec" / "factory-blueprint.yaml").read_text(encoding="utf-8"))
    ver_str = str(bp.get("spec_version") or "").strip()
    assert tuple(int(x) for x in ver_str.split(".")) >= (6, 0, 0), f"spec_version esperado >= 6.0.0, atual: {ver_str!r}"

    scripts = bp.get("scripts") or {}
    for key in (
        "configure_compliance_mode",
        "pbi_migration_orchestrator",
        "dbx_sql_executor",
        "pbi_preview_server",
    ):
        rel_path = scripts.get(key)
        assert rel_path, f"factory-blueprint.yaml deve registrar scripts.{key}"
        assert (REPO_ROOT / rel_path).exists(), f"Script registrado ausente em disco: {rel_path}"


def test_v600_audit_playbook_and_operational_runbook_synced_without_exaggeration() -> None:
    audit = (REPO_ROOT / "docs" / "RELEASE-v5.0-AUDIT.md").read_text(encoding="utf-8")
    for marker in ("v5.6.0", "v5.6.1", "v5.6.2", "v6.0.0", "não verificado"):
        assert marker in audit, f"docs/RELEASE-v5.0-AUDIT.md deve conter {marker!r}"

    playbook = (REPO_ROOT / "docs" / "USER-PLAYBOOK.md").read_text(encoding="utf-8")
    for marker in ("v6.0.0", "00-central-apresentacoes.html", "06-entregaveis-fluxo-agentico-personas.html", "zero-trace"):
        assert marker in playbook, f"docs/USER-PLAYBOOK.md deve conter {marker!r}"

    runbook = (REPO_ROOT / "docs" / "OPERATIONAL_RUNBOOK.md").read_text(encoding="utf-8")
    assert "v1.8.0" not in runbook, "docs/OPERATIONAL_RUNBOOK.md ainda está parado na v1.8.0"
    for marker in ("v6.0.0", "configure-compliance-mode.py", "apps/factory_portal/server/index.mjs"):
        assert marker in runbook, f"docs/OPERATIONAL_RUNBOOK.md deve conter {marker!r}"


def test_v600_installation_models_in_readme_hub_and_deck06_synced() -> None:
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for marker in ("v6.0.0", "Modelos de Instalação", "setup-windows.ps1", "docker compose run --rm qa", "zero-trace"):
        assert marker in readme, f"README.md deve conter {marker!r}"

    hub = (ARCH_DIR / "00-central-apresentacoes.html").read_text(encoding="utf-8")
    deck6 = (ARCH_DIR / "06-entregaveis-fluxo-agentico-personas.html").read_text(encoding="utf-8")
    assert "v6.0.0" in hub
    assert "6 modelos de instalação" in hub.lower()
    assert "v6.0.0" in deck6
    assert "filterInstall(" in deck6
    assert "MODELOS DE INSTALAÇÃO" in deck6.upper()

    utf8 = validate_utf8_no_mojibake(ARCH_DIR)
    assert utf8["ok"] is True, f"Mojibake encontrado em docs/architecture/: {utf8['issues']}"

    if PARENT_APRES.exists():
        assert (PARENT_APRES / "index.html").read_text(encoding="utf-8") == hub
        assert (PARENT_APRES / "06-entregaveis-fluxo-agentico-personas.html").read_text(encoding="utf-8") == deck6


def test_v600_portal_windows_kit_and_historical_tags_intact() -> None:
    html = (REPO_ROOT / "apps" / "factory_portal" / "public" / "index.html").read_text(encoding="utf-8")
    server = (REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs").read_text(encoding="utf-8")
    ps1 = (REPO_ROOT / "scripts" / "setup-windows.ps1").read_text(encoding="utf-8")

    assert "v6.0.0" in html
    assert "v6.0.0" in server
    assert "v6.0.0" in ps1

    for tag in ("v5.5.0", "v5.6.0", "v5.6.1", "v5.6.2"):
        chk = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-list", "-n", "1", tag],
            capture_output=True,
            text=True,
            check=False,
        )
        if chk.returncode == 0:
            anc = subprocess.run(
                ["git", "-C", str(REPO_ROOT), "merge-base", "--is-ancestor", tag, "HEAD"],
                capture_output=True,
                text=True,
                check=False,
            )
            assert anc.returncode == 0, f"Tag histórica {tag} deixou de ser ancestral de HEAD"
