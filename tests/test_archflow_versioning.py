"""Deterministic tests for Archflow Overwrite Guard & Versioning Validator."""

import importlib.util
from pathlib import Path


def _load_validator():
    spec = importlib.util.spec_from_file_location(
        "archflow_guard", Path("scripts/validate-archflow-versioning.py")
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_archflow_guard_passes_when_repo_is_clean() -> None:
    mod = _load_validator()
    res = mod.check_archflow_versioning(Path("."))
    assert res["ok"] is True
    assert res["unarchived_root_artifact"] is False


def test_archflow_guard_blocks_unarchived_root_artifact_and_passes_after_archive(tmp_path: Path) -> None:
    mod = _load_validator()
    root_html = tmp_path / "architecture-diagram.html"
    root_html.write_text("<html><body>v1</body></html>", encoding="utf-8")

    blocked = mod.check_archflow_versioning(tmp_path)
    assert blocked["ok"] is False
    assert blocked["status"] == "NEEDS_VERSIONING"
    assert blocked["unarchived_root_artifact"] is True

    snap_dir = tmp_path / "docs" / "architecture" / "v2026-12-22-DEM-002"
    snap_dir.mkdir(parents=True)
    (snap_dir / "DEM-002-slides.html").write_text("<html><body>v1</body></html>", encoding="utf-8")

    ok_res = mod.check_archflow_versioning(tmp_path)
    assert ok_res["ok"] is True
    assert ok_res["status"] == "ARCHIVED"
