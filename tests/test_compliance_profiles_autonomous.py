"""TDD tests (DEM-024 / v5.6.2): Autonomous compliance profiles (standard -> no-hooks -> zero-trace).

Verifies:
1. Default starting profile is Profile 1 (`standard`) on a normal writable host.
2. Autonomous adaptation to `no-hooks` under restricted shell / Windows BaseContainer / Databricks Apps / FACTORY_ALLOW_HOOKS=0.
3. Autonomous adaptation to `zero-trace` under DLP/PII strict mode / FACTORY_ALLOW_FILE_TRACE=0 / read-only workspace.
4. Reversible hook archiving (`.github/hooks` <-> `.github/hooks.disabled`) with zero file loss.
5. `zero-trace` evidence redaction strips raw stdout/PII/secrets/paths while preserving SHA-256 and pass/fail counts.
6. Fail-closed rejection of invalid profile names.
7. Factory Portal `/api/portal/status` exposes `complianceProfile` accurately across runtimes.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_default_starts_at_profile_1_standard_on_normal_host(tmp_path: Path) -> None:
    from databricks_factory.governance.compliance_profile import detect_compliance_profile

    res = detect_compliance_profile(
        repo_root=tmp_path,
        mode="auto",
        env={},
        platform_name="darwin",
        has_posix_shell=True,
        repo_writable=True,
    )
    assert res["starting_profile"] == "standard"
    assert res["selected_profile"] == "standard"
    assert res["auto_adjusted"] is False
    assert res["skills_enabled"] is True
    assert res["hooks_enabled"] is True
    assert res["file_trace_mode"] == "full"


@pytest.mark.parametrize(
    ("env", "platform_name", "has_posix_shell"),
    [
        ({"FACTORY_ALLOW_HOOKS": "0"}, "linux", True),
        ({"FACTORY_RUNTIME": "databricks-apps"}, "linux", True),
        ({"DATABRICKS_APP_NAME": "fabrica-dge-portal-dev"}, "linux", True),
        ({"POWERSHELL_LANGUAGE_MODE": "ConstrainedLanguage"}, "win32", False),
        ({}, "win32", False),
    ],
)
def test_autonomous_downgrade_to_no_hooks_when_hooks_unsupported(
    tmp_path: Path,
    env: dict[str, str],
    platform_name: str,
    has_posix_shell: bool,
) -> None:
    from databricks_factory.governance.compliance_profile import detect_compliance_profile

    res = detect_compliance_profile(
        repo_root=tmp_path,
        mode="auto",
        env=env,
        platform_name=platform_name,
        has_posix_shell=has_posix_shell,
        repo_writable=True,
    )
    assert res["starting_profile"] == "standard"
    assert res["selected_profile"] == "no-hooks"
    assert res["auto_adjusted"] is True
    assert res["skills_enabled"] is True
    assert res["hooks_enabled"] is False
    assert res["file_trace_mode"] == "full"
    assert len(res["reasons"]) >= 1


@pytest.mark.parametrize(
    ("env", "repo_writable"),
    [
        ({"FACTORY_ALLOW_FILE_TRACE": "0"}, True),
        ({"FACTORY_PII_STRICT": "1"}, True),
        ({"CORPORATE_DLP_MODE": "1"}, True),
        ({"FACTORY_EPHEMERAL_TRACE": "1"}, True),
        ({}, False),
    ],
)
def test_autonomous_downgrade_to_zero_trace_under_dlp_or_readonly(
    tmp_path: Path,
    env: dict[str, str],
    repo_writable: bool,
) -> None:
    from databricks_factory.governance.compliance_profile import detect_compliance_profile

    res = detect_compliance_profile(
        repo_root=tmp_path,
        mode="auto",
        env=env,
        platform_name="linux",
        has_posix_shell=True,
        repo_writable=repo_writable,
    )
    assert res["starting_profile"] == "standard"
    assert res["selected_profile"] == "zero-trace"
    assert res["auto_adjusted"] is True
    assert res["skills_enabled"] is True
    assert res["hooks_enabled"] is False
    assert res["file_trace_mode"] == "sanitized-metadata-only"
    assert len(res["reasons"]) >= 1


def test_invalid_profile_fails_closed(tmp_path: Path) -> None:
    from databricks_factory.governance.compliance_profile import detect_compliance_profile

    with pytest.raises(ValueError, match="Perfil de compliance inválido"):
        detect_compliance_profile(repo_root=tmp_path, mode="unsafe-mode", env={})

    with pytest.raises(ValueError, match="Perfil de compliance inválido"):
        detect_compliance_profile(
            repo_root=tmp_path,
            mode="auto",
            env={"FACTORY_COMPLIANCE_PROFILE": "bogus"},
        )


def test_reversible_hook_archiving_preserves_every_file_byte_for_byte(tmp_path: Path) -> None:
    from databricks_factory.governance.compliance_profile import apply_compliance_profile

    hooks_dir = tmp_path / ".github" / "hooks"
    (hooks_dir / "secrets-scanner").mkdir(parents=True)
    orig_brief = '{"version": 1, "hooks": {"Stop": []}}\n'
    orig_scan = "#!/usr/bin/env bash\necho ok\n"
    (hooks_dir / "brief-spec.json").write_text(orig_brief, encoding="utf-8")
    (hooks_dir / "secrets-scanner" / "scan-secrets.sh").write_text(orig_scan, encoding="utf-8")

    # Apply no-hooks -> archives .github/hooks into .github/hooks.disabled without deleting
    r1 = apply_compliance_profile(tmp_path, profile="no-hooks", dry_run=False)
    assert r1["selected_profile"] == "no-hooks"
    assert not hooks_dir.exists()
    disabled_dir = tmp_path / ".github" / "hooks.disabled"
    assert (disabled_dir / "brief-spec.json").read_text(encoding="utf-8") == orig_brief
    assert (disabled_dir / "secrets-scanner" / "scan-secrets.sh").read_text(encoding="utf-8") == orig_scan

    # Restore standard -> brings back every file byte-for-byte
    r2 = apply_compliance_profile(tmp_path, profile="standard", dry_run=False)
    assert r2["selected_profile"] == "standard"
    assert not disabled_dir.exists()
    assert (hooks_dir / "brief-spec.json").read_text(encoding="utf-8") == orig_brief
    assert (hooks_dir / "secrets-scanner" / "scan-secrets.sh").read_text(encoding="utf-8") == orig_scan


def test_zero_trace_evidence_sanitization_strips_raw_stdout_pii_and_tokens() -> None:
    from databricks_factory.governance.compliance_profile import sanitize_evidence_payload

    raw_payload = {
        "command": "pytest -q tests/test_orders.py",
        "exit_code": 0,
        "stdout": (
            "Testing user alice.demo@corp.internal marker=SENSITIVE_VALUE_999 "
            "path=/Users/private/work\n12 passed, 0 failed in 0.42s\n"
        ),
        "stderr": "WARN: C:\\Users\\private\\secret.pbit",
    }
    clean = sanitize_evidence_payload(raw_payload)
    serialized = json.dumps(clean)

    assert clean["redacted"] is True
    assert clean["exit_code"] == 0
    assert clean["passed_count"] == 12
    assert clean["failed_count"] == 0
    assert len(clean["stdout_sha256"]) == 64
    assert "alice.demo@corp.internal" not in serialized
    assert "SENSITIVE_VALUE_999" not in serialized
    assert "/Users/private/work" not in serialized
    assert "secret.pbit" not in serialized


def test_cli_configure_compliance_mode_auto_and_portal_status_integration(tmp_path: Path) -> None:
    cli = REPO_ROOT / "scripts" / "configure-compliance-mode.py"
    assert cli.exists(), "scripts/configure-compliance-mode.py ausente"

    proc = subprocess.run(
        [sys.executable, str(cli), "--repo-root", str(tmp_path), "--mode", "auto"],
        capture_output=True,
        text=True,
        check=True,
        env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(REPO_ROOT / "src")},
    )
    data = json.loads(proc.stdout)
    assert data["starting_profile"] == "standard"
    assert data["selected_profile"] in {"standard", "no-hooks", "zero-trace"}

    # Portal server exposes autonomous complianceProfile in resolveComplianceProfile
    node_check = subprocess.run(
        [
            "node",
            "-e",
            (
                "import('./apps/factory_portal/server/index.mjs').then(m => {"
                "  const p1 = m.resolveComplianceProfile({});"
                "  const p2 = m.resolveComplianceProfile({ FACTORY_RUNTIME: 'databricks-apps' });"
                "  const p3 = m.resolveComplianceProfile({ FACTORY_ALLOW_FILE_TRACE: '0' });"
                "  console.log(JSON.stringify({ p1, p2, p3 }));"
                "});"
            ),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    portal_profiles = json.loads(node_check.stdout.strip().splitlines()[-1])
    assert portal_profiles["p1"]["startingProfile"] == "standard"
    assert portal_profiles["p1"]["selectedProfile"] == "standard"
    assert portal_profiles["p2"]["selectedProfile"] == "no-hooks"
    assert portal_profiles["p3"]["selectedProfile"] == "zero-trace"
