"""TDD Gate (DEM-023 / v5.6.1): Unified presentation hub, Deck 06 (12 deliverables + animated agentic flow + personas), modern README index, and BI/Portal UI polish."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from databricks_factory.powerbi.preview_server import validate_utf8_no_mojibake

REPO_ROOT = Path(__file__).resolve().parents[1]
ARCH_DIR = REPO_ROOT / "docs" / "architecture"
PARENT_APRES = REPO_ROOT.parent / "apresentacoes"


def test_unified_presentation_hub_exists_links_all_decks_and_syncs() -> None:
    hub = ARCH_DIR / "00-central-apresentacoes.html"
    assert hub.exists(), "Central Unificada docs/architecture/00-central-apresentacoes.html ausente"
    txt = hub.read_text(encoding="utf-8")

    # Animated SVG macro flowchart + embedded viewer iframe
    assert "<svg" in txt and ("@keyframes" in txt or "animateMotion" in txt), (
        "Central Unificada deve incluir fluxograma animado em SVG"
    )
    assert "<iframe" in txt, "Central Unificada deve oferecer viewer integrado para navegar nas apresentações específicas"

    expected_decks = (
        "01-fluxo-entrega-dge-if.html",
        "02-fluxo-entrega-edd-converge.html",
        "03-funcionamento-fabrica-agentica-databricks.html",
        "04-modulos-conversas-comandos-e-resultados.html",
        "05-visao-executiva-sem-codigo-modulos-e-fluxos.html",
        "06-entregaveis-fluxo-agentico-personas.html",
        "pbi-rebuilt-fake-demo.html",
    )
    for deck in expected_decks:
        assert deck in txt, f"Central Unificada não referencia {deck}"
        assert (ARCH_DIR / deck).exists(), f"Deck referenciado {deck} não existe em docs/architecture/"

    if PARENT_APRES.exists():
        parent_index = PARENT_APRES / "index.html"
        assert parent_index.exists(), "../apresentacoes/index.html ausente"
        assert parent_index.read_text(encoding="utf-8") == txt, (
            "../apresentacoes/index.html deve estar sincronizado com docs/architecture/00-central-apresentacoes.html"
        )


def test_deck_06_covers_12_deliverables_animated_agentic_flow_and_4_personas() -> None:
    deck6 = ARCH_DIR / "06-entregaveis-fluxo-agentico-personas.html"
    assert deck6.exists(), "Deck 06 docs/architecture/06-entregaveis-fluxo-agentico-personas.html ausente"
    txt = deck6.read_text(encoding="utf-8")
    low = txt.lower()

    assert "<svg" in txt and ("@keyframes" in txt or "animateMotion" in txt), (
        "Deck 06 deve incluir fluxograma agêntico animado em SVG"
    )
    for persona in ("engenheiro de dados", "analista de dados", "engenheiro de ia", "fde"):
        assert persona in low, f"Deck 06 deve cobrir a persona '{persona}'"

    for topic in (
        "power bi",
        "html",
        "react",
        "genie",
        "databricks apps",
        "medallion",
        "metric view",
        "ontologia",
        "finops",
        "próximo gate",
        "melhor momento",
    ):
        assert topic in low, f"Deck 06 deve documentar '{topic}'"

    utf8 = validate_utf8_no_mojibake(ARCH_DIR)
    assert utf8["ok"] is True, f"Mojibake encontrado em docs/architecture/: {utf8['issues']}"

    if PARENT_APRES.exists():
        parent_deck6 = PARENT_APRES / "06-entregaveis-fluxo-agentico-personas.html"
        assert parent_deck6.exists(), "../apresentacoes/06-entregaveis-fluxo-agentico-personas.html ausente"
        assert parent_deck6.read_text(encoding="utf-8") == txt, (
            "../apresentacoes/06-entregaveis-fluxo-agentico-personas.html diverge de docs/architecture/"
        )


def test_readme_has_animated_svg_mermaid_agentic_flow_personas_and_valid_index() -> None:
    svg = REPO_ROOT / "assets" / "macro-flow-agentic.svg"
    assert svg.exists(), "assets/macro-flow-agentic.svg ausente"
    svg_txt = svg.read_text(encoding="utf-8")
    assert "<svg" in svg_txt and ("@keyframes" in svg_txt or "<animate" in svg_txt), (
        "assets/macro-flow-agentic.svg deve conter animação vetorial"
    )

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    low = readme.lower()
    assert "assets/macro-flow-agentic.svg" in readme, "README.md deve exibir o fluxograma animado assets/macro-flow-agentic.svg"
    assert "```mermaid" in readme, "README.md deve incluir fluxograma Mermaid do macro fluxo agêntico"
    assert "00-central-apresentacoes.html" in readme, "README.md deve linkar a Central Unificada de Apresentações"
    assert "06-entregaveis-fluxo-agentico-personas.html" in readme, "README.md deve linkar o Deck 06"

    for persona in ("engenheiro de dados", "analista de dados", "engenheiro de ia", "fde"):
        assert persona in low, f"README.md deve incluir orientação para a persona '{persona}'"

    for keyword in ("melhor momento", "próximo gate", "índice central", "entregáveis finais"):
        assert keyword in low, f"README.md deve conter seção/coluna '{keyword}'"

    # Verify every relative markdown file link inside the Central Index section resolves on disk
    idx_pos = low.find("## índice central")
    assert idx_pos != -1, "README.md deve conter seção '## Índice Central'"
    idx_section = readme[idx_pos : idx_pos + 6000]
    links = re.findall(r"\]\(([^)#\s]+)\)", idx_section)
    local_links = [lnk for lnk in links if not lnk.startswith(("http://", "https://", "mailto:"))]
    assert len(local_links) >= 10, f"Índice Central deve linkar >= 10 arquivos/apresentações locais, achou {len(local_links)}"
    for rel in local_links:
        target = (REPO_ROOT / rel).resolve()
        assert target.exists(), f"Link quebrado no Índice Central do README.md: {rel}"

    bp = yaml.safe_load((REPO_ROOT / "docs" / "spec" / "factory-blueprint.yaml").read_text(encoding="utf-8"))
    ver = tuple(int(x) for x in str(bp.get("spec_version") or "0.0.0").split("."))
    assert ver >= (5, 6, 1), f"spec_version deve ser >= 5.6.1, obtido {bp.get('spec_version')!r}"


def test_live_ui_polish_fixes_applied_in_bi_app_and_portal() -> None:
    bi_app = (REPO_ROOT / "apps" / "orders_bi_app" / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "FINANÇAS & SEGUROS" not in bi_app and "FINANÇAS &amp; SEGUROS" not in bi_app, (
        "App.tsx ainda exibe cabeçalho antigo 'FINANÇAS & SEGUROS'"
    )
    assert "6 visões analíticas" not in bi_app, "App.tsx ainda diz '6 visões analíticas' em vez de 5"
    assert "PEDIDOS & FINANÇAS" in bi_app or "PEDIDOS &amp; FINANÇAS" in bi_app
    assert "5 visões analíticas" in bi_app

    charts = (
        REPO_ROOT / "apps" / "orders_bi_app" / "src" / "components" / "datashow" / "FinanceInsuranceCharts.tsx"
    ).read_text(encoding="utf-8")
    # Gauge bottom title must sit clearly below 0%/100% arc ticks (>= 42% offsetCenter)
    m_off = re.search(r"title:\s*\{[^}]*offsetCenter:\s*\[0,\s*'(\d+)%'\]", charts, re.DOTALL)
    assert m_off is not None and int(m_off.group(1)) >= 42, (
        "MarginGaugeChart title.offsetCenter deve ser >= 42% para não sobrepor os ticks 0%/100%"
    )

    portal_html = (REPO_ROOT / "apps" / "factory_portal" / "public" / "index.html").read_text(encoding="utf-8")
    portal_srv = (REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs").read_text(encoding="utf-8")

    assert "v5.6.1" in portal_html, "Portal index.html deve exibir v5.6.1"
    assert "v5.6.1" in portal_srv, "Portal server/index.mjs deve informar v5.6.1"
    assert "insurance-underwriting-funnel" not in portal_html, (
        "Portal Modo C não deve manter o card removido 'insurance-underwriting-funnel'"
    )
    assert "Seguros: Subscrição" not in portal_html, "Portal não deve conter texto residual de seguros sobre pedidos"
    assert "Gauge 88%" not in portal_html, "Portal não deve exibir meta fixa 'Gauge 88%'"
    assert "00-central-apresentacoes.html" in portal_srv, (
        "Portal server/index.mjs deve expor a Central Unificada 00-central-apresentacoes.html"
    )
    assert "06-entregaveis-fluxo-agentico-personas.html" in portal_srv, (
        "Portal server/index.mjs deve expor o Deck 06"
    )
