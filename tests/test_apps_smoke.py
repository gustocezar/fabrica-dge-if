"""Smoke tests determinísticos dos servidores Node dos Apps (Cockpit DGE-IF + Orders BI App)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_cockpit_dge_if_server_smoke():
    proc = subprocess.run(
        ["node", str(REPO_ROOT / "apps" / "cockpit" / "server" / "index.mjs"), "--smoke"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert data["demandsCount"] >= 2
    assert data["nodesCount"] >= 8
    assert data["intakeOk"] is True
    assert data["archflowStatus"] == "CLEAN"


def test_orders_bi_databricks_app_server_smoke():
    proc = subprocess.run(
        ["node", str(REPO_ROOT / "apps" / "orders_bi_app" / "server" / "index.mjs"), "--smoke"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert data["all"]["rowCount"] == 7
    assert data["all"]["parity"]["passed"] is True
    assert data["all"]["parity"]["maxDiffPct"] == 0.0
    assert "`Country Code` = 'BR'" in data["br"]["generatedSql"]
    assert len(data["br"]["byCountry"]) == 1
    assert data["empty"]["rowCount"] == 0


def test_factory_unified_portal_smoke():
    proc = subprocess.run(
        ["node", str(REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs"), "--smoke"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert data["portalStatus"]["dualMode"]["localhostAndDocker"] is True
    assert data["portalStatus"]["dualMode"]["databricksAppsSingleSlot"] is True
    assert data["portalStatus"]["dualMode"]["privatePbitZeroGit"] is True
    assert data["metricSample"]["summary"]["netRevenue"] == 486000
