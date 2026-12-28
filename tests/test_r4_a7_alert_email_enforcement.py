"""Rodada 4 — A7 (TDD):
- databricks.yml não usa example.com como default de alert_email;
- resolve-target-config.py exige alert_email no deploy e reprova vazio ou *@example.com em hml e prod;
- Aceita override real via parâmetro ou variável de ambiente (BUNDLE_VAR_alert_email / DATABRICKS_ALERT_EMAIL) sem e-mail pessoal no Git.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
RESOLVER_SCRIPT = REPO_ROOT / "scripts" / "resolve-target-config.py"
DATABRICKS_YML = REPO_ROOT / "databricks.yml"


def _load_resolver():
    spec = importlib.util.spec_from_file_location("resolve_target_config_r4", RESOLVER_SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a7_databricks_yml_does_not_default_alert_email_to_example_com():
    doc = yaml.safe_load(DATABRICKS_YML.read_text(encoding="utf-8"))
    default_email = str(((doc.get("variables") or {}).get("alert_email") or {}).get("default") or "")
    assert "example.com" not in default_email.lower(), (
        f"databricks.yml não pode manter '{default_email}' (example.com) como default de alert_email"
    )


@pytest.mark.parametrize("target", ["hml", "prod"])
def test_a7_resolver_rejects_missing_or_example_alert_email_in_hml_and_prod(target, monkeypatch):
    monkeypatch.delenv("BUNDLE_VAR_alert_email", raising=False)
    monkeypatch.delenv("DATABRICKS_ALERT_EMAIL", raising=False)
    mod = _load_resolver()

    with pytest.raises(ValueError, match="alert_email"):
        mod.resolve_target_config(REPO_ROOT, target=target, warehouse_id="wh-valid-123")

    with pytest.raises(ValueError, match="example\\.com"):
        mod.resolve_target_config(
            REPO_ROOT,
            target=target,
            warehouse_id="wh-valid-123",
            alert_email="data-platform-alerts@example.com",
        )


@pytest.mark.parametrize("target", ["hml", "prod"])
def test_a7_resolver_accepts_real_alert_email_via_arg_or_env(target, monkeypatch):
    monkeypatch.delenv("BUNDLE_VAR_alert_email", raising=False)
    monkeypatch.delenv("DATABRICKS_ALERT_EMAIL", raising=False)
    mod = _load_resolver()

    out_arg = mod.resolve_target_config(
        REPO_ROOT,
        target=target,
        warehouse_id="wh-valid-123",
        alert_email="data-alerts@corp-platform.internal",
    )
    assert out_arg["ok"] is True
    assert out_arg["alert_email"] == "data-alerts@corp-platform.internal"

    monkeypatch.setenv("BUNDLE_VAR_alert_email", "ops-alerts@corp-platform.internal")
    out_env = mod.resolve_target_config(REPO_ROOT, target=target, warehouse_id="wh-valid-123")
    assert out_env["ok"] is True
    assert out_env["alert_email"] == "ops-alerts@corp-platform.internal"
