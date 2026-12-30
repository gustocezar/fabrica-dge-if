"""Rodada 5 — A1 (TDD):
- Preparar `v5.3.1` (`spec_version: "5.3.1"`) com o hotfix FX (`FROM VALUES` em lotes) já presente na `main`;
- NÃO mover as tags históricas `v5.2.0` (`3583863`/`a594034`) nem `v5.3.0` (`5815ed8`/`baabf99`);
- Registrar explicitamente em `docs/RELEASE-v5.0-AUDIT.md` o problema conhecido da `v5.3.0`
  (`StackOverflowError` na carga FX de 730 dias) recomendando `v5.3.1` em vez de `v5.3.0`.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_a1_spec_version_is_5_3_1_and_historical_tags_unmoved() -> None:
    bp = yaml.safe_load((REPO_ROOT / "docs" / "spec" / "factory-blueprint.yaml").read_text(encoding="utf-8"))
    version = str(bp.get("spec_version") or "").strip()
    assert version == "5.3.1", f"Esperado spec_version == '5.3.1', obtido: {version!r}"

    # Código atual já contém o hotfix de lotes VALUES (não UNION ALL)
    fx_src = (REPO_ROOT / "src" / "databricks_factory" / "metrics" / "bcb_ptax_sync.py").read_text(encoding="utf-8")
    assert "FROM VALUES" in fx_src, "bcb_ptax_sync.py deve usar FROM VALUES em lotes (hotfix StackOverflowError)"

    for tag, expected_prefixes in (
        ("v5.2.0", ("3583863", "a594034")),
        ("v5.3.0", ("5815ed8", "baabf99")),
    ):
        proc = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-list", "-n", "1", tag],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            sha = proc.stdout.strip()
            assert sha.startswith(expected_prefixes), (
                f"Tag histórica {tag} foi movida para {sha} (esperado {expected_prefixes})!"
            )


def test_a1_release_audit_documents_v5_3_0_known_fx_issue_and_v5_3_1() -> None:
    audit = (REPO_ROOT / "docs" / "RELEASE-v5.0-AUDIT.md").read_text(encoding="utf-8")
    lower = audit.lower()
    assert "v5.3.1" in audit, "docs/RELEASE-v5.0-AUDIT.md deve documentar a preparação da v5.3.1"
    assert "stackoverflowerror" in lower, (
        "docs/RELEASE-v5.0-AUDIT.md deve registrar explicitamente o StackOverflowError conhecido na tag v5.3.0"
    )
    assert "problema conhecido" in lower or "não instalar" in lower or "não implantar" in lower, (
        "docs/RELEASE-v5.0-AUDIT.md deve alertar explicitamente sobre o problema conhecido da v5.3.0"
    )
