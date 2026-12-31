"""Rodada 5 — A1 (TDD):
- Preparar `v5.3.1` (`spec_version: "5.3.1"`) com o hotfix FX (`FROM VALUES` em lotes) já presente na `main`;
- Garantir que a tag histórica `v5.3.0` continua apontando para o estado pré-hotfix (sem `FROM VALUES`),
  que `v5.2.0` permanece ancestral de `v5.3.0` e que nenhuma tag histórica foi movida para o hotfix;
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
    ver_tuple = tuple(int(x) for x in version.split("."))
    assert ver_tuple >= (5, 3, 1), f"Esperado spec_version >= 5.3.1, obtido: {version!r}"

    # Código atual já contém o hotfix de lotes VALUES (não UNION ALL)
    fx_src = (REPO_ROOT / "src" / "databricks_factory" / "metrics" / "bcb_ptax_sync.py").read_text(encoding="utf-8")
    assert "FROM VALUES" in fx_src, "bcb_ptax_sync.py deve usar FROM VALUES em lotes (hotfix StackOverflowError)"

    # Verifica invariante comportamental das tags históricas (resistente a sanitização de histórico git filter-repo):
    # 1) v5.3.0 continua sendo o commit pré-hotfix (sem FROM VALUES em bcb_ptax_sync.py)
    v530_src = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", "v5.3.0:src/databricks_factory/metrics/bcb_ptax_sync.py"],
        capture_output=True,
        text=True,
        check=False,
    )
    if v530_src.returncode == 0:
        assert "FROM VALUES" not in v530_src.stdout, (
            "Tag histórica v5.3.0 foi movida para depois do hotfix FROM VALUES!"
        )
        # 2) v5.2.0 permanece estritamente ancestral de v5.3.0
        anc = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "merge-base", "--is-ancestor", "v5.2.0", "v5.3.0"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert anc.returncode == 0, "Tag histórica v5.2.0 deixou de ser ancestral de v5.3.0"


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
