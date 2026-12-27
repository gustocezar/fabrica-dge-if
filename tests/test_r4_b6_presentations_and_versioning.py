"""Rodada 4 — B6 (TDD):
Apresentações e versões consistentes na v5.3.0:
  1. `docs/spec/factory-blueprint.yaml` avança para `spec_version: "5.3.0"` (nova versão,
     sem mover a tag histórica `v5.2.0`).
  2. No DGE-IF (`01-fluxo-entrega-dge-if.html`), a afirmação de prova física cita o gate
     real do B3 (`validate-dge-evidences.py`).
  3. No EDD (`02-fluxo-entrega-edd-converge.html`), os slides distinguem claramente
     o que já foi executado vs. capacidade disponível (9 Passes / THE BARRIER ainda
     não executados ponta a ponta).
  4. A pasta pai `../apresentacoes/` (quando presente ao lado do repo) está sincronizada
     com os decks `v5.3.0` (sem versões antigas `v4.3.0` ou `112/112`).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
ARCH_DIR = REPO_ROOT / "docs" / "architecture"
PARENT_APRES = REPO_ROOT.parent / "apresentacoes"


def test_b6_spec_version_bumped_to_5_3_0_without_moving_v5_2_0_tag() -> None:
    bp = yaml.safe_load((REPO_ROOT / "docs" / "spec" / "factory-blueprint.yaml").read_text(encoding="utf-8"))
    version = str(bp.get("spec_version") or "").strip()
    major, minor, _ = (int(x) for x in version.split("."))
    assert (major, minor) >= (5, 3), f"spec_version deveria ser >= 5.3.0, atual: {version}"

    # Confirma que a tag v5.2.0 não foi movida (se existir no clone local)
    tag_check = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "rev-list", "-n", "1", "v5.2.0"],
        capture_output=True,
        text=True,
        check=False,
    )
    if tag_check.returncode == 0:
        tag_sha = tag_check.stdout.strip()
        assert tag_sha.startswith(("3583863", "a594034")), (
            f"Tag histórica v5.2.0 foi movida inesperadamente para {tag_sha}!"
        )


def test_b6_decks_are_honest_about_edd_passes_and_b3_evidence_gate() -> None:
    dge_deck = ARCH_DIR / "01-fluxo-entrega-dge-if.html"
    if dge_deck.exists():
        text = dge_deck.read_text(encoding="utf-8")
        assert "validate-dge-evidences.py" in text, (
            "01-fluxo-entrega-dge-if.html deve respaldar a prova física com validate-dge-evidences.py (B3)"
        )

    edd_deck = ARCH_DIR / "02-fluxo-entrega-edd-converge.html"
    if edd_deck.exists():
        text = edd_deck.read_text(encoding="utf-8")
        lower = text.lower()
        assert "capacidade disponível" in lower or "não executad" in lower, (
            "02-fluxo-entrega-edd-converge.html deve distinguir claramente capacidade disponível (9 passes/THE BARRIER) vs. executado"
        )


def test_b6_parent_apresentacoes_folder_synced_if_present() -> None:
    if not PARENT_APRES.exists():
        return
    idx = (PARENT_APRES / "index.html").read_text(encoding="utf-8")
    assert "v5.3.0" in idx, "apresentacoes/index.html ainda está defasado (esperado v5.3.0)"
    assert "v4.3.0" not in idx, "apresentacoes/index.html ainda exibe v4.3.0"
    assert "112/112" not in idx, "apresentacoes/index.html ainda exibe contagem antiga 112/112"

    for name in (
        "01-fluxo-entrega-dge-if.html",
        "02-fluxo-entrega-edd-converge.html",
        "03-funcionamento-fabrica-agentica-databricks.html",
    ):
        local_deck = ARCH_DIR / name
        parent_deck = PARENT_APRES / name
        if local_deck.exists() and parent_deck.exists():
            assert parent_deck.read_text(encoding="utf-8") == local_deck.read_text(encoding="utf-8"), (
                f"apresentacoes/{name} diverge de docs/architecture/{name}"
            )
