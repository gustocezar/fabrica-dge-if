"""Autonomous compliance profile engine (standard -> no-hooks -> zero-trace).

Starts at Profile 1 (`standard`) by default and autonomously adapts to:
- `no-hooks` when the host/runtime blocks or does not support IDE/shell hooks
  (e.g., Windows without POSIX shell, PowerShell ConstrainedLanguage,
  Databricks Apps cloud runtime, or explicit `FACTORY_ALLOW_HOOKS=0`).
- `zero-trace` when corporate DLP/PII policy or read-only workspace forbids
  persisting raw execution traces/outputs to repository files.

Hook toggling is strictly reversible (`.github/hooks` <-> `.github/hooks.disabled`)
with zero destructive deletion.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import sys
import tempfile
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DEFAULT_STARTING_PROFILE = "standard"
VALID_PROFILES: tuple[str, ...] = ("standard", "no-hooks", "zero-trace")
VALID_MODES: tuple[str, ...] = ("auto", *VALID_PROFILES)

_TRUTHY = {"1", "true", "yes", "on"}
_FALSY = {"0", "false", "no", "off"}

_PASSED_RE = re.compile(r"\b(\d+)\s+passed\b", re.IGNORECASE)
_FAILED_RE = re.compile(r"\b(\d+)\s+(?:failed|errors?)\b", re.IGNORECASE)


def _is_truthy(val: str | None) -> bool:
    return (val or "").strip().lower() in _TRUTHY


def _is_falsy(val: str | None) -> bool:
    return (val or "").strip().lower() in _FALSY


def _probe_repo_writable(repo_root: Path) -> bool:
    try:
        if not repo_root.exists():
            return False
        probe = repo_root / ".factory-write-probe.tmp"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def _probe_posix_shell() -> bool:
    return shutil.which("bash") is not None or shutil.which("sh") is not None


def _profile_capabilities(profile: str) -> dict[str, Any]:
    if profile == "standard":
        return {
            "skills_enabled": True,
            "hooks_enabled": True,
            "file_trace_mode": "full",
            "pbit_processing_mode": "in-memory-zero-git",
            "trace_root": "repository",
        }
    if profile == "no-hooks":
        return {
            "skills_enabled": True,
            "hooks_enabled": False,
            "file_trace_mode": "full",
            "pbit_processing_mode": "in-memory-zero-git",
            "trace_root": "repository",
        }
    return {
        "skills_enabled": True,
        "hooks_enabled": False,
        "file_trace_mode": "sanitized-metadata-only",
        "pbit_processing_mode": "in-memory-zero-git",
        "trace_root": tempfile.gettempdir(),
    }


def detect_compliance_profile(
    repo_root: Path | None = None,
    *,
    mode: str = "auto",
    env: Mapping[str, str] | None = None,
    platform_name: str | None = None,
    has_posix_shell: bool | None = None,
    repo_writable: bool | None = None,
) -> dict[str, Any]:
    """Select the safest compatible compliance profile, starting from Profile 1 (`standard`)."""
    norm_mode = (mode or "auto").strip().lower()
    if norm_mode not in VALID_MODES:
        raise ValueError(
            f"Perfil de compliance inválido: {mode!r}. Use um de: {', '.join(VALID_MODES)}."
        )

    eff_env = os.environ if env is None else env
    eff_platform = (platform_name or sys.platform).lower()
    eff_posix = _probe_posix_shell() if has_posix_shell is None else bool(has_posix_shell)
    eff_writable = (
        _probe_repo_writable(repo_root)
        if (repo_writable is None and repo_root is not None)
        else (True if repo_writable is None else bool(repo_writable))
    )

    env_override = (eff_env.get("FACTORY_COMPLIANCE_PROFILE") or "").strip().lower()
    if env_override and env_override not in VALID_MODES:
        raise ValueError(
            f"Perfil de compliance inválido em FACTORY_COMPLIANCE_PROFILE: {env_override!r}. "
            f"Use um de: {', '.join(VALID_MODES)}."
        )

    reasons: list[str] = []
    selected = DEFAULT_STARTING_PROFILE
    auto_adjusted = False

    if norm_mode != "auto":
        selected = norm_mode
        reasons.append(f"Seleção explícita via parâmetro --mode={norm_mode}.")
    elif env_override and env_override != "auto":
        selected = env_override
        reasons.append(f"Seleção explícita via FACTORY_COMPLIANCE_PROFILE={env_override}.")
    else:
        # Autonomous evaluation starting from Profile 1 (`standard`)
        zero_trace_reasons: list[str] = []
        if _is_falsy(eff_env.get("FACTORY_ALLOW_FILE_TRACE")):
            zero_trace_reasons.append("FACTORY_ALLOW_FILE_TRACE=0 proíbe rastro bruto em arquivo.")
        if _is_truthy(eff_env.get("FACTORY_PII_STRICT")):
            zero_trace_reasons.append("FACTORY_PII_STRICT=1 ativo (política estrita de privacidade/PII).")
        if _is_truthy(eff_env.get("CORPORATE_DLP_MODE")):
            zero_trace_reasons.append("CORPORATE_DLP_MODE=1 ativo (prevenção corporativa de vazamento de dados).")
        if _is_truthy(eff_env.get("FACTORY_EPHEMERAL_TRACE")):
            zero_trace_reasons.append("FACTORY_EPHEMERAL_TRACE=1 exige rastros apenas efêmeros fora do Git.")
        if not eff_writable:
            zero_trace_reasons.append("Workspace somente leitura — não é possível gravar rastros no repositório.")

        no_hooks_reasons: list[str] = []
        if _is_falsy(eff_env.get("FACTORY_ALLOW_HOOKS")):
            no_hooks_reasons.append("FACTORY_ALLOW_HOOKS=0 desativa hooks locais/IDE.")
        if (eff_env.get("FACTORY_RUNTIME") or "").strip().lower() == "databricks-apps" or bool(
            (eff_env.get("DATABRICKS_APP_NAME") or "").strip()
        ):
            no_hooks_reasons.append("Execução em Databricks Apps (cloud) — hooks de IDE/shell não se aplicam.")
        if (eff_env.get("POWERSHELL_LANGUAGE_MODE") or "").strip().lower() == "constrainedlanguage":
            no_hooks_reasons.append("PowerShell em ConstrainedLanguage — hooks de shell podem falhar.")
        if eff_platform.startswith("win") and not eff_posix:
            no_hooks_reasons.append("Windows sem shell POSIX (bash/sh) — usando Skills + CI sem hooks.")

        if zero_trace_reasons:
            selected = "zero-trace"
            auto_adjusted = True
            reasons.extend(zero_trace_reasons)
        elif no_hooks_reasons:
            selected = "no-hooks"
            auto_adjusted = True
            reasons.extend(no_hooks_reasons)
        else:
            selected = DEFAULT_STARTING_PROFILE
            reasons.append("Ambiente compatível com escrita e hooks; mantido Perfil 1 (standard).")

    caps = _profile_capabilities(selected)
    return {
        "requested_mode": norm_mode,
        "starting_profile": DEFAULT_STARTING_PROFILE,
        "selected_profile": selected,
        "auto_adjusted": auto_adjusted,
        **caps,
        "reasons": reasons,
        "reversible_backup_dir": ".github/hooks.disabled",
        "signals": {
            "platform": eff_platform,
            "has_posix_shell": eff_posix,
            "repo_writable": eff_writable,
            "runtime": (eff_env.get("FACTORY_RUNTIME") or "local").strip() or "local",
        },
    }


def apply_compliance_profile(
    repo_root: Path,
    *,
    profile: str = "auto",
    dry_run: bool = False,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Reversibly apply a compliance profile (never deletes `.github/hooks`)."""
    decision = detect_compliance_profile(repo_root=repo_root, mode=profile, env=env)
    selected = decision["selected_profile"]

    hooks_dir = repo_root / ".github" / "hooks"
    disabled_dir = repo_root / ".github" / "hooks.disabled"
    actions: list[str] = []

    if decision["hooks_enabled"]:
        if disabled_dir.exists() and not hooks_dir.exists():
            actions.append("restore:.github/hooks.disabled->.github/hooks")
            if not dry_run:
                shutil.move(str(disabled_dir), str(hooks_dir))
        elif disabled_dir.exists() and hooks_dir.exists():
            actions.append("merge_restore:.github/hooks.disabled->.github/hooks")
            if not dry_run:
                for item in disabled_dir.iterdir():
                    dest = hooks_dir / item.name
                    if not dest.exists():
                        shutil.move(str(item), str(dest))
                if not any(disabled_dir.iterdir()):
                    disabled_dir.rmdir()
        else:
            actions.append("noop:hooks_already_active")
    else:
        if hooks_dir.exists() and not disabled_dir.exists():
            actions.append("archive:.github/hooks->.github/hooks.disabled")
            if not dry_run:
                shutil.move(str(hooks_dir), str(disabled_dir))
        elif hooks_dir.exists() and disabled_dir.exists():
            actions.append("merge_archive:.github/hooks->.github/hooks.disabled")
            if not dry_run:
                for item in hooks_dir.iterdir():
                    dest = disabled_dir / item.name
                    if not dest.exists():
                        shutil.move(str(item), str(dest))
                if not any(hooks_dir.iterdir()):
                    hooks_dir.rmdir()
        else:
            actions.append("noop:hooks_already_archived")

    return {
        **decision,
        "applied": not dry_run,
        "dry_run": dry_run,
        "actions": actions,
        "hooks_dir_active": hooks_dir.exists(),
        "hooks_backup_present": disabled_dir.exists(),
        "selected_profile": selected,
    }


def sanitize_evidence_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Strip raw stdout/stderr (PII, tokens, local paths) for `zero-trace` evidence records."""
    raw_stdout = str(payload.get("stdout") or "")
    raw_stderr = str(payload.get("stderr") or "")
    combined = f"{raw_stdout}\n{raw_stderr}"

    passed_matches = [int(m) for m in _PASSED_RE.findall(combined)]
    failed_matches = [int(m) for m in _FAILED_RE.findall(combined)]

    return {
        "command": str(payload.get("command") or ""),
        "exit_code": int(payload.get("exit_code", 0)),
        "passed_count": passed_matches[-1] if passed_matches else 0,
        "failed_count": failed_matches[-1] if failed_matches else 0,
        "stdout_sha256": hashlib.sha256(raw_stdout.encode("utf-8")).hexdigest(),
        "stderr_sha256": hashlib.sha256(raw_stderr.encode("utf-8")).hexdigest(),
        "stdout_bytes": len(raw_stdout.encode("utf-8")),
        "stderr_bytes": len(raw_stderr.encode("utf-8")),
        "redacted": True,
        "redaction_profile": "zero-trace",
        "recorded_at_utc": datetime.now(UTC).isoformat(),
    }
