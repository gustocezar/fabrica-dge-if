"""Rodada 5 — A7 (TDD):
1. `databricks.yml` NÃO pode definir `default: ""` (nem qualquer default vazio/exemplo) para
   `variables.alert_email`, de forma que `databricks bundle deploy -t prod` direto exija a variável.
2. `scripts/resolve-target-config.py` recusa TODOS os domínios de exemplo RFC 2606
   (`example.com`, `example.org`, `example.net`, `.example`, `.invalid`, `.test`, `.localhost`).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DATABRICKS_YML = REPO_ROOT / "databricks.yml"
RESOLVER_SCRIPT = REPO_ROOT / "scripts" / "resolve-target-config.py"


def _load_resolver():
    spec = importlib.util.spec_from_file_location("resolve_target_config_r5_a7", RESOLVER_SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a7_databricks_yml_requires_alert_email_without_default() -> None:
    doc = yaml.safe_load(DATABRICKS_YML.read_text(encoding="utf-8"))
    alert_var = (doc.get("variables") or {}).get("alert_email")
    assert isinstance(alert_var, dict), "variables.alert_email deve existir em databricks.yml"
    assert "default" not in alert_var, (
        f"variables.alert_email em databricks.yml NÃO pode ter 'default' (encontrado: {alert_var.get('default')!r}) "
        f"— o próprio bundle deve exigir a variável no deploy."
    )


@pytest.mark.parametrize(
    "bad_email",
    [
        "alerts@example.com",
        "alerts@sub.example.com",
        "alerts@example.org",
        "alerts@sub.example.org",
        "alerts@example.net",
        "alerts@sub.example.net",
        "alerts@corp.example",
        "alerts@corp.invalid",
        "alerts@corp.test",
        "alerts@localhost",
    ],
)
@pytest.mark.parametrize("target", ["hml", "prod"])
def test_a7_resolver_rejects_all_example_domains(bad_email: str, target: str, monkeypatch) -> None:
    monkeypatch.delenv("BUNDLE_VAR_alert_email", raising=False)
    monkeypatch.delenv("DATABRICKS_ALERT_EMAIL", raising=False)
    mod = _load_resolver()
    with pytest.raises(ValueError, match="domínio proibido|alert_email"):
        mod.resolve_target_config(
            REPO_ROOT,
            target=target,
            warehouse_id="wh-valid-123",
            alert_email=bad_email,
        )


def test_a7_resolver_accepts_real_corporate_alert_email(monkeypatch) -> None:
    monkeypatch.delenv("BUNDLE_VAR_alert_email", raising=False)
    monkeypatch.delenv("DATABRICKS_ALERT_EMAIL", raising=False)
    mod = _load_resolver()
    out = mod.resolve_target_config(
        REPO_ROOT,
        target="prod",
        warehouse_id="wh-valid-123",
        alert_email="data-alerts@corp-platform.internal",
    )
    assert out["ok"] is True
    assert out["alert_email"] == "data-alerts@corp-platform.internal"
