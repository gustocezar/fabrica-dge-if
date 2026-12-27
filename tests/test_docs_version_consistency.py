"""Guardrail de consistência entre spec_version, README, Playbook, Portal e Apresentações HTML.

Lê `spec_version` de `docs/spec/factory-blueprint.yaml` como fonte única da verdade
e reprova drift de versão, métricas antigas (40/40, 103/103), caminhos depreciados
(`raw_landing/factory_state`), prefixos de IDs reais e rótulos não comprovados.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


def _spec_version() -> str:
    data = yaml.safe_load(
        (REPO_ROOT / "docs" / "spec" / "factory-blueprint.yaml").read_text(encoding="utf-8")
    )
    version = str(data.get("spec_version") or "").strip()
    assert re.match(r"^\d+\.\d+\.\d+$", version), f"spec_version inválido: {version!r}"
    return version


def _presentation_files() -> list[Path]:
    arch_dir = REPO_ROOT / "docs" / "architecture"
    return sorted(
        p
        for p in arch_dir.glob("0*-*.html")
        if p.name in {
            "01-fluxo-entrega-dge-if.html",
            "02-fluxo-entrega-edd-converge.html",
            "03-funcionamento-fabrica-agentica-databricks.html",
        }
    )


def test_blueprint_version_is_at_least_5_2_0():
    version = _spec_version()
    major, minor, _patch = (int(x) for x in version.split("."))
    assert (major, minor) >= (5, 2), f"Blueprint ainda defasado: {version}"


def test_readme_matches_blueprint_version_and_factual_fx():
    version = _spec_version()
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert f"v{version}" in readme, f"README.md não referencia v{version}"
    assert "bcb_ptax_latest_rates" not in readme, (
        "README.md ainda aponta bcb_ptax_latest_rates como tabela FX primária (deve ser bcb_ptax_daily_rates)"
    )
    assert not re.search(r"100%\s+validad", readme, re.IGNORECASE), (
        "README.md não deve declarar '100% validado'"
    )


def test_user_playbook_matches_version_and_dedicated_portal_state_volume():
    version = _spec_version()
    playbook = (REPO_ROOT / "docs" / "USER-PLAYBOOK.md").read_text(encoding="utf-8")
    assert f"v{version}" in playbook, f"docs/USER-PLAYBOOK.md não referencia v{version}"
    assert "v4.4" not in playbook, "docs/USER-PLAYBOOK.md ainda exibe rótulo v4.4"
    assert "raw_landing/factory_state" not in playbook, (
        "docs/USER-PLAYBOOK.md ainda aponta para o volume antigo raw_landing/factory_state"
    )
    assert "portal_state" in playbook, (
        "docs/USER-PLAYBOOK.md deve documentar o volume exclusivo portal_state"
    )


def test_portal_ui_and_server_match_version_and_have_no_hardcoded_103_fallback():
    version = _spec_version()
    html = (REPO_ROOT / "apps" / "factory_portal" / "public" / "index.html").read_text(
        encoding="utf-8"
    )
    server = (REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs").read_text(
        encoding="utf-8"
    )
    assert f"v{version}" in html, f"Portal index.html não referencia v{version}"
    assert "v4.4" not in html, "Portal index.html ainda exibe rótulo v4.4"
    assert "?? 103" not in html, "Portal index.html ainda contém fallback fixo ?? 103"
    assert f"v{version}" in server, f"Portal server/index.mjs não referencia v{version}"
    assert "v4.4" not in server, "Portal server/index.mjs ainda exibe rótulo v4.4"


def test_architecture_presentations_match_version_and_have_no_stale_metrics_or_ids():
    version = _spec_version()
    decks = _presentation_files()
    assert len(decks) >= 2, f"Apresentações HTML esperadas ausentes: {decks}"
    for deck in decks:
        text = deck.read_text(encoding="utf-8")
        assert f"v{version}" in text, f"{deck.name} não referencia v{version}"
        assert "v4.4" not in text, f"{deck.name} ainda contém rótulo v4.4"
        assert "40/40 testes" not in text, f"{deck.name} ainda exibe contagem defasada 40/40 testes"
        assert "103/103" not in text, f"{deck.name} ainda exibe contagem defasada 103/103"
        assert "01f1fedb" not in text, (
            f"{deck.name} ainda contém prefixo de ID real do Genie Space (01f1fedb)"
        )
        assert not re.search(r"100%\s+validad", text, re.IGNORECASE), (
            f"{deck.name} não deve declarar '100% validado'"
        )


def test_release_audit_covers_v5_2_0_and_honest_unverified_scope():
    audit = (REPO_ROOT / "docs" / "RELEASE-v5.0-AUDIT.md").read_text(encoding="utf-8")
    assert "v5.2.0" in audit, "docs/RELEASE-v5.0-AUDIT.md ainda não documenta a v5.2.0"
    assert "Rodada 3" in audit, "docs/RELEASE-v5.0-AUDIT.md deve incluir evidências da Rodada 3"
    assert "não verificado" in audit.lower(), (
        "docs/RELEASE-v5.0-AUDIT.md deve declarar explicitamente o escopo não verificado (ex.: hml/prod ao vivo)"
    )
