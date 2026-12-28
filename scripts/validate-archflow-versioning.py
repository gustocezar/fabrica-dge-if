"""Archflow Overwrite Guard & Versioning Validator.

Playbook DGE-IF Rule:
`/archflow`, `/archflow-slides`, `/archflow-diagram`, and `/archflow-walkthrough`
all overwrite the exact same root file (`architecture-diagram.html`).

This validator checks whether `architecture-diagram.html` exists at the repository root
without an identical SHA-256 archived copy under `docs/architecture/vYYYY-MM-DD-DEM-<id>/`.
If an unarchived root artifact is detected, it fails closed (exit 1) and instructs the
operator/agent to version it first with `./scripts/archive-delivery.sh DEM-<id> <mode>`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_archflow_versioning(repo_root: Path) -> dict[str, Any]:
    root_artifact = repo_root / "architecture-diagram.html"
    arch_dir = repo_root / "docs" / "architecture"

    archived_hashes: dict[str, str] = {}
    versioned_dirs: list[str] = []

    if arch_dir.exists():
        for entry in sorted(arch_dir.iterdir()):
            if entry.is_dir() and entry.name.startswith("v"):
                versioned_dirs.append(entry.name)
                for html_file in entry.glob("*.html"):
                    archived_hashes[sha256_file(html_file)] = str(html_file.relative_to(repo_root))

    if not root_artifact.exists():
        return {
            "ok": True,
            "status": "CLEAN",
            "unarchived_root_artifact": False,
            "versioned_snapshots_count": len(versioned_dirs),
            "versioned_snapshots": versioned_dirs,
            "message": "Nenhum architecture-diagram.html pendente na raiz; seguro para rodar novo comando /archflow.",
        }

    root_hash = sha256_file(root_artifact)
    matched = archived_hashes.get(root_hash)
    if matched:
        return {
            "ok": True,
            "status": "ARCHIVED",
            "unarchived_root_artifact": False,
            "root_sha256": root_hash[:12],
            "archived_copy": matched,
            "versioned_snapshots_count": len(versioned_dirs),
            "message": f"architecture-diagram.html já versionado em {matched}. Seguro gerar novo diagrama ou remover o arquivo da raiz.",
        }

    return {
        "ok": False,
        "status": "NEEDS_VERSIONING",
        "unarchived_root_artifact": True,
        "root_sha256": root_hash[:12],
        "versioned_snapshots_count": len(versioned_dirs),
        "recommended_command": "./scripts/archive-delivery.sh DEM-001 slides",
        "message": "BLOQUEADO: architecture-diagram.html na raiz ainda não foi arquivado em docs/architecture/vYYYY-MM-DD-DEM-<id>/. Versione antes de executar outro comando /archflow para evitar sobrescrita!",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Archflow root artifact versioning")
    parser.add_argument("--repo-root", default=".", help="Repository root path")
    args = parser.parse_args(argv)

    res = check_archflow_versioning(Path(args.repo_root).resolve())
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
