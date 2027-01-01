"""TDD tests for Rodada 6 B5: Post-rewrite commit references must resolve in Git, with old->new mapping table and re-clone notice."""

from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
AUDIT_DOC = REPO_ROOT / "docs" / "RELEASE-v5.0-AUDIT.md"
LEDGER_DOC = REPO_ROOT / "docs" / "RETROACTIVE-WORK-LEDGER.md"


def _has_git_dir() -> bool:
    return (REPO_ROOT / ".git").exists()


def _commit_exists(sha: str) -> bool:
    return (
        subprocess.run(
            ["git", "-C", str(REPO_ROOT), "cat-file", "-e", f"{sha}^{{commit}}"],
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )


def _tag_sha(tag: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(REPO_ROOT), "rev-list", "-n", "1", tag],
        text=True,
    ).strip()[:7]


def test_r6_b5_release_audit_documents_rewrite_mapping_table_and_reclone_warning() -> None:
    txt = AUDIT_DOC.read_text(encoding="utf-8")
    low = txt.lower()
    assert "reescrita" in low, "RELEASE-v5.0-AUDIT.md deve registrar a reescrita de histórico de 31/12/2026"
    assert "clones antigos" in low or "refazer o clone" in low or "re-clon" in low, (
        "RELEASE-v5.0-AUDIT.md deve avisar que clones antigos precisam ser refeitos"
    )

    if _has_git_dir():
        # Current tags v5.2.0 and v5.3.0 must be cited by their real post-rewrite SHAs
        sha_v520 = _tag_sha("v5.2.0")
        sha_v530 = _tag_sha("v5.3.0")
        assert sha_v520 in txt, f"SHA atual da tag v5.2.0 ({sha_v520}) ausente em RELEASE-v5.0-AUDIT.md"
        assert sha_v530 in txt, f"SHA atual da tag v5.3.0 ({sha_v530}) ausente em RELEASE-v5.0-AUDIT.md"
        assert _commit_exists(sha_v520)
        assert _commit_exists(sha_v530)
    else:
        assert "v5.2.0" in txt and "v5.3.0" in txt, (
            "RELEASE-v5.0-AUDIT.md deve manter a tabela de mapeamento pós-reescrita para v5.2.0 e v5.3.0"
        )

    # The v5.3.0 warning banner must NOT cite broken pre-rewrite SHAs as current tags
    for line in txt.splitlines():
        if "Problema conhecido na tag `v5.3.0`" in line:
            assert "5815ed8" not in line and "baabf99" not in line, (
                f"Aviso da tag v5.3.0 ainda cita SHAs pré-reescrita quebrados: {line}"
            )


def test_r6_b5_retroactive_ledger_uses_valid_post_rewrite_tag_reference() -> None:
    txt = LEDGER_DOC.read_text(encoding="utf-8")
    assert "eee4d56" not in txt and "1dd96bc" not in txt and "6576a48" not in txt, (
        "RETROACTIVE-WORK-LEDGER.md ainda cita SHAs pré-reescrita quebrados"
    )
    if _has_git_dir():
        sha_v520 = _tag_sha("v5.2.0")
        assert sha_v520 in txt, f"RETROACTIVE-WORK-LEDGER.md deve citar SHA atual da tag v5.2.0 ({sha_v520})"
    else:
        assert "v5.2.0" in txt, "RETROACTIVE-WORK-LEDGER.md deve referenciar a tag v5.2.0 pós-reescrita"
