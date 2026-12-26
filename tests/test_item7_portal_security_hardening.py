"""Item 7 (TDD): endurecimento de segurança do Portal (Origin check, shell escape em propose-pr, auditoria de aprovação, Docker 127.0.0.1)."""

from __future__ import annotations

import http.server
import json
import os
import shlex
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


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _start_portal(tmp_path: Path):
    port = _free_port()
    env = {
        **os.environ,
        "HOST": "127.0.0.1",
        "PORT": str(port),
        "FACTORY_STATE_DIR": str(tmp_path / "state"),
    }
    proc = subprocess.Popen(
        ["node", str(PORTAL_SERVER)],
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
    raise AssertionError("Portal failed to start")


def _post(url: str, payload: dict, extra_headers: dict[str, str] | None = None) -> tuple[int, dict]:
    headers = {"Content-Type": "application/json", **(extra_headers or {})}
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def test_cross_origin_post_is_blocked_with_403_and_same_origin_allowed(tmp_path: Path):
    proc, port = _start_portal(tmp_path)
    try:
        st_evil, body_evil = _post(
            f"http://127.0.0.1:{port}/api/factory/propose-pr",
            {"title": "test"},
            extra_headers={"Origin": "https://evil.example.com"},
        )
        assert st_evil == 403 and body_evil.get("error") == "ORIGIN_FORBIDDEN", f"Esperado 403, veio {st_evil}: {body_evil}"

        st_ok, body_ok = _post(
            f"http://127.0.0.1:{port}/api/factory/propose-pr",
            {"title": "test"},
            extra_headers={"Origin": f"http://127.0.0.1:{port}"},
        )
        assert st_ok == 200 and body_ok.get("ok") is True
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_propose_pr_safely_escapes_shell_metacharacters_in_title(tmp_path: Path):
    proc, port = _start_portal(tmp_path)
    try:
        malicious_title = 'feat: $(whoami) `id` "breakout" \'single\''
        st, body = _post(
            f"http://127.0.0.1:{port}/api/factory/propose-pr",
            {"title": malicious_title, "branch": "feat/safe-branch"},
        )
        assert st == 200
        cmd = body["ghPrCommand"]
        # Não pode usar aspas duplas sem escape em volta do título (permitiria expansão de $(...) e `...`)
        assert f'-m "{malicious_title}"' not in cmd
        assert f'--title "{malicious_title}"' not in cmd
        # Parsing POSIX com shlex deve preservar o título literalmente como único argumento
        tokens = shlex.split(cmd)
        assert malicious_title in tokens, f"Título não preservado com escape POSIX seguro: {cmd}"
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_assessment_decisions_record_approved_by_and_approved_at(tmp_path: Path):
    proc, port = _start_portal(tmp_path)
    try:
        st, body = _post(
            f"http://127.0.0.1:{port}/api/assessment/decisions",
            {"portfolioDecisions": [{"measure": "Net Revenue", "decision": "keep"}], "improvementDecisions": []},
            extra_headers={"x-forwarded-email": "auditor.corporativo@empresa.com"},
        )
        assert st == 200 and body.get("ok") is True
        audit = body.get("audit") or body.get("backlog", {}).get("last_decision_audit")
        assert isinstance(audit, dict), f"Auditoria de decisão ausente: {body}"
        assert audit.get("approved_by") == "auditor.corporativo@empresa.com"
        assert audit.get("approved_at") and "T" in audit["approved_at"]
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_docker_compose_publishes_all_ports_only_on_127_0_0_1():
    doc = yaml.safe_load((REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    found_ports = []
    for svc_name, svc in (doc.get("services") or {}).items():
        for p in svc.get("ports") or []:
            found_ports.append((svc_name, str(p)))
            assert str(p).startswith("127.0.0.1:"), f"Serviço {svc_name} expõe porta fora de 127.0.0.1: {p}"
    assert len(found_ports) >= 2


def test_portal_rbac_enforces_executor_and_approver_groups_when_enabled(tmp_path: Path):
    class _ScimHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            tok = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
            users = {
                "tok-viewer": {"userName": "viewer@example.com", "groups": [{"display": "viewers-readonly"}]},
                "tok-steward": {"userName": "steward@example.com", "groups": [{"display": "data-stewards"}]},
            }
            if self.path.endswith("/api/2.0/preview/scim/v2/Me") and tok in users:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(users[tok]).encode("utf-8"))
                return
            self.send_response(401)
            self.end_headers()

        def log_message(self, fmt, *args):
            return

    scim_port = _free_port()
    scim_srv = http.server.HTTPServer(("127.0.0.1", scim_port), _ScimHandler)
    threading.Thread(target=scim_srv.serve_forever, daemon=True).start()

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
    try:
        for _ in range(30):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as r:
                    if r.status == 200:
                        break
            except (OSError, urllib.error.URLError):
                time.sleep(0.1)

        # Sem grupo aprovador no SCIM (mesmo forjando cabeçalho cliente) -> 403 RBAC_FORBIDDEN
        st_deny, body_deny = _post(
            f"http://127.0.0.1:{port}/api/assessment/decisions",
            {"portfolioDecisions": [], "improvementDecisions": []},
            extra_headers={"x-forwarded-access-token": "tok-viewer", "x-portal-role": "data-stewards"},
        )
        assert st_deny == 403 and body_deny.get("error") == "RBAC_FORBIDDEN"

        # Com grupo aprovador resolvido no servidor SCIM -> 200 OK
        st_ok, body_ok = _post(
            f"http://127.0.0.1:{port}/api/assessment/decisions",
            {"portfolioDecisions": [], "improvementDecisions": []},
            extra_headers={"x-forwarded-access-token": "tok-steward"},
        )
        assert st_ok == 200 and body_ok.get("ok") is True
    finally:
        proc.terminate()
        proc.wait(timeout=5)
        scim_srv.shutdown()
