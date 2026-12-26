"""Rodada 2 — A5 (TDD): RBAC server-side no Portal, ignorando cabeçalhos forjados, default-deny em POST e ligado no deploy."""

from __future__ import annotations

import http.server
import json
import os
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
PORTAL_SERVER = REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs"
PORTAL_BUNDLE = REPO_ROOT / "apps" / "factory_portal" / "databricks.yml"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _start_mock_scim_server(token_to_user: dict[str, dict]) -> tuple[http.server.HTTPServer, int]:
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            auth = self.headers.get("Authorization", "")
            tok = auth.removeprefix("Bearer ").strip()
            if self.path.endswith("/api/2.0/preview/scim/v2/Me") and tok in token_to_user:
                body = json.dumps(token_to_user[tok]).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(401)
            self.end_headers()

        def log_message(self, fmt, *args):
            return

    port = _free_port()
    srv = http.server.HTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def _start_portal(tmp_path: Path, scim_port: int) -> tuple[subprocess.Popen, int]:
    port = _free_port()
    env = {
        **os.environ,
        "HOST": "127.0.0.1",
        "PORT": str(port),
        "FACTORY_STATE_DIR": str(tmp_path / "rbac_state"),
        "PORTAL_ENFORCE_RBAC": "1",
        "DATABRICKS_HOST": f"http://127.0.0.1:{scim_port}",
    }
    proc = subprocess.Popen(
        ["node", str(PORTAL_SERVER)],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    for _ in range(40):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as r:
                if r.status == 200:
                    return proc, port
        except (OSError, urllib.error.URLError):
            time.sleep(0.1)
    proc.kill()
    raise AssertionError("Portal failed to start")


def _post(url: str, payload: dict, headers: dict[str, str] | None = None) -> tuple[int, dict]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **(headers or {})},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            return err.code, json.loads(raw)
        except json.JSONDecodeError:
            return err.code, {"raw": raw}


def test_portal_deploy_manifest_enables_rbac():
    doc = yaml.safe_load(PORTAL_BUNDLE.read_text(encoding="utf-8"))
    env_list = doc["resources"]["apps"]["factory_portal"]["config"]["env"]
    env_map = {e["name"]: str(e.get("value", "")) for e in env_list}
    assert env_map.get("PORTAL_ENFORCE_RBAC") == "1", (
        f"apps/factory_portal/databricks.yml precisa ativar PORTAL_ENFORCE_RBAC='1' no deploy: {env_map}"
    )


def test_forged_client_role_headers_are_rejected_and_server_side_scim_groups_govern_all_post_routes(tmp_path: Path):
    scim_srv, scim_port = _start_mock_scim_server(
        {
            "tok-viewer": {"userName": "viewer@example.com", "groups": [{"display": "viewers-readonly"}]},
            "tok-approver": {"userName": "lead@example.com", "groups": [{"display": "data-platform-leads"}]},
        }
    )
    proc, port = _start_portal(tmp_path, scim_port)
    try:
        # 1. Cabeçalhos forjados pelo cliente (X-Portal-Role / X-Portal-Groups / X-Forwarded-Groups) DEVEM receber 403
        forged_headers = {
            "x-portal-role": "data-platform-leads",
            "x-portal-groups": "data-platform-leads,data-stewards,data-platform-engineers",
            "x-forwarded-groups": "data-platform-leads",
            "x-forwarded-access-token": "tok-viewer",
        }
        for route, body in (
            ("/api/assessment/decisions", {"portfolioDecisions": [], "improvementDecisions": []}),
            ("/api/assessment/apply", {}),
            ("/api/pbi-universal/create", {"title": "Test"}),
            ("/api/pbi-universal/edit-preserve", {"name": "M1"}),
            ("/api/portal/action", {"action": "pbi-regression"}),
        ):
            st, resp = _post(f"http://127.0.0.1:{port}{route}", body, headers=forged_headers)
            assert st == 403, f"Rota {route} aceitou cabeçalho forjado! status={st} resp={resp}"

        # 2. Rota POST nova sem regra explícita DEVE ser negada por padrão (default-deny 403), mesmo para aprovador
        st_unmapped, resp_unmapped = _post(
            f"http://127.0.0.1:{port}/api/unknown-new-post-route",
            {},
            headers={"x-forwarded-access-token": "tok-approver"},
        )
        assert st_unmapped == 403, f"Rota POST sem regra deveria ser negada (403), retornou {st_unmapped}: {resp_unmapped}"

        # 3. Usuário autenticado cujo grupo vem do servidor SCIM (data-platform-leads) recebe 200
        st_ok, resp_ok = _post(
            f"http://127.0.0.1:{port}/api/assessment/decisions",
            {"portfolioDecisions": [], "improvementDecisions": []},
            headers={"x-forwarded-access-token": "tok-approver"},
        )
        assert st_ok == 200 and resp_ok.get("ok") is True, f"Usuário autorizado via SCIM deveria receber 200: {st_ok} {resp_ok}"
        assert resp_ok["audit"]["approved_by"] == "lead@example.com"
    finally:
        proc.terminate()
        proc.wait(timeout=5)
        scim_srv.shutdown()
