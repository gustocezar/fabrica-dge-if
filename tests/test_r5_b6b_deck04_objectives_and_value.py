"""Rodada 5 — B6b (TDD):
Deck 04 (`04-modulos-conversas-comandos-e-resultados.html`):
  - atualizado para `v5.3.1`;
  - cada um dos 7 módulos (`m1..m7`) declara explicitamente `objective`, `intent` e `gain`
    (Objetivo, Intenção e Ganho de Negócio);
  - sincronizado com `../apresentacoes/04-modulos-conversas-comandos-e-resultados.html`.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ARCH_DIR = REPO_ROOT / "docs" / "architecture"
PARENT_APRES = REPO_ROOT.parent / "apresentacoes"


def test_b6b_deck04_v531_and_all_7_modules_have_objective_intent_gain() -> None:
    deck04 = ARCH_DIR / "04-modulos-conversas-comandos-e-resultados.html"
    assert deck04.exists(), "Deck 04 ausente"
    txt = deck04.read_text(encoding="utf-8")
    assert "v5.3.1" in txt, "Deck 04 deve estar atualizado para v5.3.1"
    assert txt.count("objective:") >= 7, f"Esperado objective: nos 7 módulos do Deck 04, obtido: {txt.count('objective:')}"
    assert txt.count("intent:") >= 7, f"Esperado intent: nos 7 módulos do Deck 04, obtido: {txt.count('intent:')}"
    assert txt.count("gain:") >= 7, f"Esperado gain: nos 7 módulos do Deck 04, obtido: {txt.count('gain:')}"

    parent_copy = PARENT_APRES / deck04.name
    if parent_copy.exists():
        assert parent_copy.read_text(encoding="utf-8") == txt, "apresentacoes/04-*.html diverge de docs/architecture/"
