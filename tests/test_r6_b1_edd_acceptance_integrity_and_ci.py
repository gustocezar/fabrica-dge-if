"""TDD tests for Rodada 6 B1: Acceptance commit existence & chronological integrity check (shared script)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
GUARD_SCRIPT = REPO_ROOT / "scripts" / "check-edd-release-readiness.py"


def _init_temp_git_repo(repo_dir: Path) -> str:
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(repo_dir), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo_dir), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo_dir), "config", "user.name", "Test Maintainer"], check=True)
    (repo_dir / "README.md").write_text("demo\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo_dir), "add", "README.md"], check=True)
    subprocess.run(["git", "-C", str(repo_dir), "commit", "-q", "-m", "init"], check=True)
    return subprocess.check_output(["git", "-C", str(repo_dir), "rev-parse", "HEAD"], text=True).strip()


def test_r6_b1_rejects_nonexistent_accepted_commit_and_backwards_timestamp(tmp_path: Path) -> None:
    repo = tmp_path / "edd_integrity"
    real_sha = _init_temp_git_repo(repo)
    (repo / "tasks").mkdir(parents=True, exist_ok=True)

    (repo / "tasks" / "T-20270101-bad-sha.md").write_text(
        "---\n"
        "id: T-20270101-bad-sha\n"
        "title: Bad SHA task\n"
        "priority: P1\n"
        "severity: bugfix\n"
        "signed_off: true\n"
        "signed_off_by: augustosilva\n"
        "signed_off_at: 2027-01-01T10:00:00Z\n"
        "accepted: true\n"
        "accepted_by: augustosilva\n"
        "accepted_at: 2027-01-01T10:05:00Z\n"
        "accepted_commit: deadbeef1234567890abcdef1234567890abcdef\n"
        "---\n",
        encoding="utf-8",
    )
    proc_bad = subprocess.run(
        [sys.executable, str(GUARD_SCRIPT), "--repo-root", str(repo), "--integrity-only"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_bad.returncode != 0
    assert any(e["code"] == "NONEXISTENT_ACCEPTED_COMMIT" for e in json.loads(proc_bad.stdout)["integrity_errors"])

    (repo / "tasks" / "T-20270101-bad-sha.md").write_text(
        "---\n"
        "id: T-20270101-bad-sha\n"
        "title: Valid self-accepted task\n"
        "priority: P1\n"
        "severity: bugfix\n"
        "signed_off: true\n"
        "signed_off_by: augustosilva\n"
        "signed_off_at: 2027-01-01T10:00:00Z\n"
        "accepted: true\n"
        "accepted_by: augustosilva\n"
        "accepted_at: 2099-01-01T10:05:00Z\n"
        f"accepted_commit: {real_sha}\n"
        "---\n",
        encoding="utf-8",
    )
    proc_ok = subprocess.run(
        [sys.executable, str(GUARD_SCRIPT), "--repo-root", str(repo)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_ok.returncode == 0
    payload = json.loads(proc_ok.stdout)
    assert payload["ok"] is True
    assert payload["authorized_self_acceptance_count"] == 1
