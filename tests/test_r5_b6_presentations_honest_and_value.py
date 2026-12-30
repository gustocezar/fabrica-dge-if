"""Rodada 5 — B6 + Proposta de Valor nas Apresentações (TDD):
1. Deck 05 (`05-visao-executiva-sem-codigo-modulos-e-fluxos.html`):
   - atualizado para `v5.3.1`;
   - remove afirmações exageradas apontadas em B6 (`nenhuma mudança entra sem aprovação e prova real`;
     `quem constrói <strong>não pode</strong> dar o aceite final` como se o CI impusesse);
   - adiciona explicitamente **Objetivo**, **Intenção** e **Ganho** em todos os 7 módulos e passos da jornada
     + seção executiva de proposta de valor para venda da adoção do framework;
   - sincronizado com `../apresentacoes/05-visao-executiva-sem-codigo-modulos-e-fluxos.html`.
2. Deck 02 (`02-fluxo-entrega-edd-converge.html`, quando presente):
   - remove a contagem defasada `5 testes` e sincroniza com `../apresentacoes/`.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ARCH_DIR = REPO_ROOT / "docs" / "architecture"
PARENT_APRES = REPO_ROOT.parent / "apresentacoes"


def test_b6_deck05_is_honest_v531_and_has_objective_intent_and_gain_per_module() -> None:
    deck05 = ARCH_DIR / "05-visao-executiva-sem-codigo-modulos-e-fluxos.html"
    assert deck05.exists(), "Deck 05 executivo ausente"
    txt = deck05.read_text(encoding="utf-8")
    lower = txt.lower()

    assert "v5.3.1" in txt, "Deck 05 deve estar atualizado para v5.3.1"
    assert "nenhuma mudança entra sem aprovação e prova real" not in lower, (
        "Deck 05 ainda contém afirmação exagerada apontada em B6"
    )
    assert "quem constrói <strong>não pode</strong> dar o aceite final" not in lower, (
        "Deck 05 deve esclarecer que a separação de aceite é regra de governança + bloqueio de tag (não bloqueio automático de commit)"
    )

    # Objetivo, Intenção e Ganho presentes em cada um dos 7 módulos e passos
    assert txt.count("Objetivo:") >= 7, f"Esperado 'Objetivo:' nos 7 módulos do Deck 05, encontrado: {txt.count('Objetivo:')}"
    assert txt.count("Intenção:") >= 7, f"Esperado 'Intenção:' nos 7 módulos do Deck 05, encontrado: {txt.count('Intenção:')}"
    assert txt.count("Ganho:") >= 7, f"Esperado 'Ganho:' nos 7 módulos do Deck 05, encontrado: {txt.count('Ganho:')}"
    assert "por que adotar" in lower or "proposta de valor" in lower, (
        "Deck 05 deve conter seção executiva clara de proposta de valor para adoção do framework"
    )

    parent_copy = PARENT_APRES / deck05.name
    if parent_copy.exists():
        assert parent_copy.read_text(encoding="utf-8") == txt, "apresentacoes/05-*.html diverge de docs/architecture/"


def test_b6_deck02_removes_stale_5_testes_count() -> None:
    deck02 = ARCH_DIR / "02-fluxo-entrega-edd-converge.html"
    if not deck02.exists():
        return
    txt = deck02.read_text(encoding="utf-8")
    assert "(5 testes" not in txt and "5 testes incl." not in txt, (
        "Deck 02 ainda cita a contagem antiga de 5 testes (a suíte já passa de 220 testes)"
    )
    parent_copy = PARENT_APRES / deck02.name
    if parent_copy.exists():
        assert parent_copy.read_text(encoding="utf-8") == txt, "apresentacoes/02-*.html diverge de docs/architecture/"
