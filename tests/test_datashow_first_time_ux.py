"""TDD tests for DEM-018: First-Time User UX Polish in Orders Executive & Data Show."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "apps" / "orders_bi_app" / "src"


def test_datashow_gallery_starts_compact_handles_empty_filters_and_prompt_feedback():
    gallery = (SRC_DIR / "components" / "datashow" / "DataShowGallery.tsx").read_text(encoding="utf-8")
    # Starts collapsed/compact by default so KPIs & charts stay above the fold on 1280x800
    assert "useState(true)" in gallery, "DataShowGallery deve iniciar compacto (collapsed=true)"
    # Compact bar still provides 1-click access to all 6 models
    assert "ds-quick-strip" in gallery, "Barra compacta deve oferecer atalho para todos os 6 modelos"
    # Empty state when category + complexity yield 0 cards
    assert "visibleModels.length === 0" in gallery, "Deve tratar filtros incompatíveis sem tela vazia"
    assert "Limpar filtros" in gallery, "Estado vazio do Data Show deve oferecer botão de reset"
    # Empty submit feedback, fallback clarification, and clear input button
    assert "promptError" in gallery or "promptHint" in gallery, "Envio vazio deve orientar o usuário"
    assert "Limpar busca" in gallery or "Limpar pedido" in gallery, "Campo agêntico deve ter botão limpar"


def test_country_matrix_calculates_filtered_totals_and_clear_csv_label():
    table = (SRC_DIR / "components" / "LineageDataTable.tsx").read_text(encoding="utf-8")
    assert "getFilteredRowModel().rows" in table, "Total da matriz deve refletir linhas filtradas pela busca"
    assert "Total filtrado" in table, "Rodapé deve diferenciar total filtrado do total geral"
    assert "Exportar CSV" in table, "Botão CSV deve se chamar 'Exportar CSV' para evitar colisão de rótulo"


def test_echart_canvas_exposes_accessible_img_role_and_aria_label():
    canvas = (SRC_DIR / "components" / "EChartCanvas.tsx").read_text(encoding="utf-8")
    assert 'role="img"' in canvas, "EChartCanvas deve expor role='img'"
    assert "aria-label=" in canvas, "EChartCanvas deve expor aria-label descritivo"


def test_app_ux_fixes_empty_state_position_clipboard_demo_banner_and_light_theme():
    app = (SRC_DIR / "App.tsx").read_text(encoding="utf-8")
    css = (SRC_DIR / "styles.css").read_text(encoding="utf-8")

    # Global empty state rendered before DataShowGallery so user sees it immediately above the fold
    empty_idx = app.find("Nenhum pedido encontrado para")
    gallery_idx = app.find("<DataShowGallery")
    assert empty_idx != -1 and gallery_idx != -1 and empty_idx < gallery_idx, (
        "Estado vazio global (MX/2025) deve aparecer acima da galeria Data Show"
    )

    # Smooth scroll ref on analytical stage when switching from expanded gallery
    assert "scrollIntoView" in app, "Trocar de modelo pela vitrine expandida deve rolar suavemente ao palco"

    # Reliable copy SQL feedback with fallback
    assert "copySqlText" in app, "Cópia de SQL deve usar helper resiliente com feedback garantido"

    # Demo banner deduplication & dismissible first-time onboarding tip
    assert "demoNoticeClean" in app or "cleanDemoNotice" in app, "Banner de demo não deve duplicar o prefixo"
    assert "showQuickTip" in app, "Deve haver dica rápida dispensável para usuário novo"

    # Keyboard accessibility on clickable country KPI cards
    assert 'role="button"' in app and "onKeyDown" in app, "KPIs clicáveis devem suportar teclado e ARIA"

    # Theme-aware Light mode CSS variables for SQL box and Data Show badges
    assert "--code-bg" in css, "Bloco SQL deve usar variável CSS adaptável ao Tema Claro"
    assert "[data-theme='light'] .ds-cmp-badge" in css, "Badge de complexidade deve ter contraste no Tema Claro"

    # Existing currency safety invariants remain strictly intact
    assert "mixedCurrencies" in app
    assert "byCurrency" in app
    assert "(R$)" not in app
    assert "Frankfurter" in app or "BCE" in app
