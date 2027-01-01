#!/usr/bin/env python3
"""CLI for autonomous compliance profile selection (standard -> no-hooks -> zero-trace).

Starts at Profile 1 (`standard`) and autonomously adapts to `no-hooks` or `zero-trace`
when host/cloud/DLP signals require it, or honors an explicit `--mode`.
Hook disabling is strictly reversible (`.github/hooks` <-> `.github/hooks.disabled`).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from databricks_factory.governance.compliance_profile import (
    apply_compliance_profile,
    detect_compliance_profile,
    sanitize_evidence_payload,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Seleciona/aplica autonomamente o perfil de compliance (standard -> no-hooks -> zero-trace)."
    )
    parser.add_argument("--repo-root", default=".", help="Raiz do repositório alvo.")
    parser.add_argument(
        "--mode",
        default="auto",
        help="Modo desejado: auto (começa em standard e adapta), standard, no-hooks ou zero-trace.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Aplica alternância reversível de .github/hooks <-> .github/hooks.disabled (padrão: dry-run).",
    )
    parser.add_argument(
        "--sanitize-evidence",
        default="",
        help="Caminho de um arquivo JSON de evidência para sanitizar em modo zero-trace (imprime JSON limpo).",
    )
    args = parser.parse_args()

    if args.sanitize_evidence:
        ev_path = Path(args.sanitize_evidence)
        raw = json.loads(ev_path.read_text(encoding="utf-8"))
        print(json.dumps(sanitize_evidence_payload(raw), indent=2, ensure_ascii=False))
        return 0

    root = Path(args.repo_root).resolve()
    try:
        if args.apply:
            result = apply_compliance_profile(root, profile=args.mode, dry_run=False)
        else:
            result = detect_compliance_profile(root, mode=args.mode)
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2

    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
