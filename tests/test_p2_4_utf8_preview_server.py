"""TDD tests for P2.4: Loopback UTF-8 HTTP Preview Server, Revision Index & Anti-Mojibake Guard."""

from __future__ import annotations

import urllib.request
from pathlib import Path

import pytest

from databricks_factory.powerbi.preview_server import (
    RevisionEntry,
    build_revision_index_html,
    start_local_preview_server,
    validate_utf8_no_mojibake,
)


def test_p2_4_anti_mojibake_detects_corrupted_cp1252_and_passes_clean_utf8(tmp_path: Path):
    clean_file = tmp_path / "clean.html"
    clean_file.write_text("<h1>Relatório de Produção — Região &amp; Cotação</h1>", encoding="utf-8")
    res_clean = validate_utf8_no_mojibake(clean_file)
    assert res_clean["ok"] is True
    assert res_clean["issues"] == []

    bad_file = tmp_path / "mojibake.html"
    bad_file.write_text("<h1>RelatÃ³rio de ProduÃ§Ã£o Â— Corrompido</h1>", encoding="utf-8")
    res_bad = validate_utf8_no_mojibake(bad_file)
    assert res_bad["ok"] is False
    assert len(res_bad["issues"]) >= 1
    assert any("mojibake" in i["reason"].lower() for i in res_bad["issues"])


def test_p2_4_revision_index_has_hash_provenance_utf8_and_zero_file_links(tmp_path: Path):
    entries = [
        RevisionEntry(
            title="Executive Sales Replica",
            relative_href="rev_20261231/index.html",
            source_file="sales_model.pbit",
            source_sha256="a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456",
            generated_at="2026-12-31T19:50:00Z",
            framework_version="v5.3.1",
            has_consulted_data=False,
            homologation_state="TRANSLATED",
        )
    ]
    index_path = build_revision_index_html(entries, tmp_path)
    content = index_path.read_text(encoding="utf-8")
    assert '<meta charset="utf-8">' in content.lower()
    assert "a1b2c3d4e5f6" in content
    assert "sales_model.pbit" in content
    assert "v5.3.1" in content
    assert "TRANSLATED" in content
    assert "file://" not in content
    assert validate_utf8_no_mojibake(index_path)["ok"] is True


def test_p2_4_local_preview_server_binds_loopback_only_and_serves_utf8(tmp_path: Path):
    (tmp_path / "index.html").write_text(
        '<!doctype html><html><head><meta charset="utf-8"></head><body>Previsão &amp; Homologação</body></html>',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="127.0.0.1"):
        start_local_preview_server(tmp_path, host="0.0.0.0", port=0)

    server, url = start_local_preview_server(tmp_path, host="127.0.0.1", port=0)
    try:
        assert url.startswith("http://127.0.0.1:")
        with urllib.request.urlopen(url, timeout=5) as resp:
            assert resp.status == 200
            ctype = resp.headers.get("Content-Type", "")
            assert "charset=utf-8" in ctype.lower()
            body = resp.read().decode("utf-8")
            assert "Previsão" in body
            assert "Homologação" in body
    finally:
        server.shutdown()
        server.server_close()
