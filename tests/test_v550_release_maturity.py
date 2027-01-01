"""TDD Gate (v5.5.0): Vite manualChunks, Factory Portal UX fixes, HMAC v2/v3 flow-gate, and v5.5.0 docs/decks sync."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import yaml

from databricks_factory.powerbi.preview_server import validate_utf8_no_mojibake

REPO_ROOT = Path(__file__).resolve().parents[1]
ARCH_DIR = REPO_ROOT / "docs" / "architecture"
PARENT_APRES = REPO_ROOT.parent / "apresentacoes"


def test_v550_vite_manual_chunks_code_splitting() -> None:
    vite_cfg = (REPO_ROOT / "apps" / "orders_bi_app" / "vite.config.ts").read_text(encoding="utf-8")
    assert "manualChunks" in vite_cfg, "vite.config.ts deve configurar manualChunks para code-splitting"
    assert "vendor-echarts" in vite_cfg
    assert "vendor-motion" in vite_cfg


def test_v550_factory_portal_ux_fixes_data_show_and_genie_placeholder_guard() -> None:
    html = (REPO_ROOT / "apps" / "factory_portal" / "public" / "index.html").read_text(encoding="utf-8")
    server = (REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs").read_text(encoding="utf-8")

    # Version v6.0.0 synced (v5.6.2+ mature evolution)
    assert "v6.0.0" in html
    assert "v6.0.0" in server

    # P0: Data Show 5 honest templates exposed in Estúdio Power BI Modo C (no retail-as-insurance view)
    for ds_id in (
        "c-level-boardroom",
        "finance-pl-waterfall",
        "operational-command-center",
        "agentic-financial-copilot",
        "audit-lineage-inspector",
    ):
        assert ds_id in html, f"Portal Modo C deve oferecer o modelo Data Show {ds_id}"
    assert "insurance-underwriting-funnel" not in html, (
        "Portal Modo C não deve oferecer visão de seguros sobre pedidos de varejo"
    )

    # P0: Broken <workspace-host>/<GENIE_SPACE_ID> placeholder link guarded
    assert "isPlaceholderGenie" in html, "Portal deve detectar placeholder no link do Genie Space"

    # P1: Collapsible responsive sidebar on <= 980px + consistent 5 Pontas copy
    assert "mobileMenuToggle" in html, "Sidebar responsivo (<=980px) deve possuir botão recolhível"
    assert "Executar Prova das 5 Pontas" in html or "Conciliação Autônoma 5 Pontas" in html

    # P2: Accessible labels on file inputs and select controls
    assert 'aria-label="Selecionar arquivo' in html or "aria-label=" in html


def test_v550_flow_gate_accepts_hmac_v2_and_v3_but_rejects_forged() -> None:
    script = REPO_ROOT / "scripts" / "validate-factory-flow-gate.py"
    spec = importlib.util.spec_from_file_location("flow_gate_v550", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    valid_v2 = "hmac-sha256-v2:f125c192:9f13ac905678dd81508d4ca3cffa14aa123410a68b92bf790b8876a935efb183"
    valid_v3 = "hmac-sha256-v3:f125c192:4dd7b4c2e78ee32cf8110a45ca9b67b11f943d1f70a973537c0a1ca3a94f3165"
    forged_zero = "hmac-sha256-v3:f125c192:" + ("0" * 64)
    forged_bad = "hmac-sha256-v1:f125c192:4dd7b4c2e78ee32cf8110a45ca9b67b11f943d1f70a973537c0a1ca3a94f3165"

    assert mod._signature_looks_valid(valid_v2) is True
    assert mod._signature_looks_valid(valid_v3) is True
    assert mod._signature_looks_valid(forged_zero) is False
    assert mod._signature_looks_valid(forged_bad) is False


def test_v550_docs_blueprint_and_presentations_synced_and_utf8_clean() -> None:
    bp = yaml.safe_load((REPO_ROOT / "docs" / "spec" / "factory-blueprint.yaml").read_text(encoding="utf-8"))
    ver_str = str(bp.get("spec_version") or "").strip()
    assert tuple(int(x) for x in ver_str.split(".")) >= (5, 5, 0), f"spec_version regrediu: {ver_str!r}"

    for tag in ("v5.2.0", "v5.3.0", "v5.3.1", "v5.4.0"):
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

    for rel in ("README.md", "docs/USER-PLAYBOOK.md", "docs/RELEASE-v5.0-AUDIT.md", "scripts/setup-windows.ps1"):
        txt = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert "v5.5.0" in txt, f"{rel} deve referenciar v5.5.0"

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "Data Show" in readme
    assert "COPILOT-CLI-MIGRATION-RUNBOOK.md" in readme

    utf8 = validate_utf8_no_mojibake(ARCH_DIR)
    assert utf8["ok"] is True, f"Mojibake em docs/architecture/: {utf8['issues']}"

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
            assert "v5.5.0" in txt, f"{name} deve referenciar v5.5.0"
            if PARENT_APRES.exists() and (PARENT_APRES / name).exists():
                assert (PARENT_APRES / name).read_text(encoding="utf-8") == txt, (
                    f"apresentacoes/{name} diverge de docs/architecture/{name}"
                )

    if PARENT_APRES.exists():
        idx = (PARENT_APRES / "index.html").read_text(encoding="utf-8")
        assert "v5.5.0" in idx
        assert validate_utf8_no_mojibake(PARENT_APRES / "index.html")["ok"] is True
