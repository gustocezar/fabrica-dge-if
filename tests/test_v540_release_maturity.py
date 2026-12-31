"""TDD Gate (v5.4.0): verifies blueprint version, immutable historical tags, docs, and synced UTF-8 decks."""

from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

from databricks_factory.powerbi.preview_server import validate_utf8_no_mojibake

REPO_ROOT = Path(__file__).resolve().parents[1]
ARCH_DIR = REPO_ROOT / "docs" / "architecture"
PARENT_APRES = REPO_ROOT.parent / "apresentacoes"


def test_v540_blueprint_version_and_immutable_historical_tags() -> None:
    bp = yaml.safe_load((REPO_ROOT / "docs" / "spec" / "factory-blueprint.yaml").read_text(encoding="utf-8"))
    ver = str(bp.get("spec_version") or "").strip()
    major, minor, _patch = (int(x) for x in ver.split("."))
    assert (major, minor) >= (5, 4), f"spec_version regrediu abaixo de 5.4.0: {ver}"

    for tag in ("v5.2.0", "v5.3.0", "v5.3.1"):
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


def test_v540_docs_and_cli_references_synced() -> None:
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    playbook = (REPO_ROOT / "docs" / "USER-PLAYBOOK.md").read_text(encoding="utf-8")
    audit = (REPO_ROOT / "docs" / "RELEASE-v5.0-AUDIT.md").read_text(encoding="utf-8")
    setup = (REPO_ROOT / "scripts" / "setup-windows.ps1").read_text(encoding="utf-8")

    assert "v5.4.0" in readme
    assert "pbi-migration-orchestrator.py" in readme
    assert "v5.4.0" in playbook
    assert "pbi-migration-orchestrator.py" in playbook
    assert "v5.4.0" in audit
    assert "v5.4.0" in setup


def test_v540_presentations_synced_and_utf8_clean() -> None:
    utf8 = validate_utf8_no_mojibake(ARCH_DIR)
    assert utf8["ok"] is True, f"Mojibake encontrado em docs/architecture/: {utf8['issues']}"

    for name in (
        "01-fluxo-entrega-dge-if.html",
        "02-fluxo-entrega-edd-converge.html",
        "03-funcionamento-fabrica-agentica-databricks.html",
        "04-modulos-conversas-comandos-e-resultados.html",
        "05-visao-executiva-sem-codigo-modulos-e-fluxos.html",
    ):
        local_deck = ARCH_DIR / name
        if local_deck.exists():
            txt = local_deck.read_text(encoding="utf-8")
            assert "v5.4.0" in txt, f"{name} deve citar v5.4.0"
            if PARENT_APRES.exists() and (PARENT_APRES / name).exists():
                assert (PARENT_APRES / name).read_text(encoding="utf-8") == txt, (
                    f"apresentacoes/{name} diverge de docs/architecture/{name}"
                )

    if PARENT_APRES.exists():
        idx = (PARENT_APRES / "index.html").read_text(encoding="utf-8")
        assert "v5.4.0" in idx
        assert validate_utf8_no_mojibake(PARENT_APRES / "index.html")["ok"] is True
