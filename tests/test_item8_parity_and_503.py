"""Item 8 (TDD): sem paridade fixa, HTTP 503 quando Databricks configurado falha, e modo demonstração explícito."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PORTAL_SERVER = REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs"
BI_APP_SERVER = REPO_ROOT / "apps" / "orders_bi_app" / "server" / "index.mjs"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _start_server(server_path: Path, extra_env: dict[str, str]):
    port = _free_port()
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("DATABRICKS_HOST", "DATABRICKS_WAREHOUSE_ID", "DATABRICKS_TOKEN", "DATABRICKS_CLIENT_ID", "DATABRICKS_CLIENT_SECRET")
    }
    env.update({"HOST": "127.0.0.1", "PORT": str(port), **extra_env})
    proc = subprocess.Popen(
        ["node", str(server_path)],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    for _ in range(30):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as r:
                if r.status == 200:
                    return proc, port
        except (OSError, urllib.error.URLError):
            time.sleep(0.1)
    proc.kill()
    raise AssertionError(f"Server {server_path} failed to start")


def _get(url: str) -> tuple[int, dict]:
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def test_configured_invalid_databricks_host_returns_503_with_no_kpis():
    for server_path in (PORTAL_SERVER, BI_APP_SERVER):
        proc, port = _start_server(
            server_path,
            {
                "DATABRICKS_HOST": "http://127.0.0.1:1",
                "DATABRICKS_WAREHOUSE_ID": "wh-invalid-test",
                "DATABRICKS_TOKEN": "tok-invalid-test",
            },
        )
        try:
            status, body = _get(f"http://127.0.0.1:{port}/api/metric-view/orders_executive")
            assert status == 503, f"{server_path.name}: expected HTTP 503 on failed Databricks host, got {status} ({body})"
            assert body.get("summary") is None, f"{server_path.name}: must not return example KPIs on 503"
            assert body.get("byCountry") == []
            assert body.get("demoMode") is False
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def test_missing_parity_proof_returns_null_and_local_mode_marks_demo():
    for server_path in (PORTAL_SERVER, BI_APP_SERVER):
        proc, port = _start_server(
            server_path,
            {"PARITY_PROOF_PATH": "/tmp/does-not-exist-parity-proof-12345.json"},
        )
        try:
            status, body = _get(f"http://127.0.0.1:{port}/api/metric-view/orders_executive")
            assert status == 200
            assert body.get("demoMode") is True, f"{server_path.name}: local mode must declare demoMode=true"
            assert body.get("demoNotice"), f"{server_path.name}: local mode must include visible demoNotice"
            assert body.get("parity") is None, f"{server_path.name}: missing parity proof must return null, got {body.get('parity')}"
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def test_existing_parity_proof_returns_real_status_and_timestamp():
    for server_path in (PORTAL_SERVER, BI_APP_SERVER):
        proc, port = _start_server(server_path, {})
        try:
            status, body = _get(f"http://127.0.0.1:{port}/api/metric-view/orders_executive")
            assert status == 200
            parity = body.get("parity")
            assert isinstance(parity, dict) and parity.get("passed") is True
            assert parity.get("validatedAt"), f"{server_path.name}: parity must include validatedAt timestamp"
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
