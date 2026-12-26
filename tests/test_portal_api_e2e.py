"""Live HTTP E2E tests for Unified Factory Portal APIs (v4.0.0)."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PORTAL_SERVER = REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _req(url: str, method: str = "GET", payload: dict | None = None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.status, resp.read()


def test_portal_http_e2e_full_journey(tmp_path: Path):
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    env = {
        **os.environ,
        "HOST": "127.0.0.1",
        "PORT": str(port),
        "FACTORY_STATE_DIR": str(tmp_path / "durable_state"),
    }
    proc = subprocess.Popen(["node", str(PORTAL_SERVER)], cwd=str(REPO_ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for _ in range(30):
            try:
                st, _ = _req(f"{base}/api/health")
                if st == 200:
                    break
            except (OSError, urllib.error.URLError):
                time.sleep(0.15)
        else:
            raise AssertionError("Portal server failed to start in time")

        # 1. Status + Persistence Mode
        st, body = _req(f"{base}/api/portal/status")
        assert st == 200
        status_data = json.loads(body)
        assert status_data["ok"] is True
        assert status_data["dualMode"]["persistenceMode"] == "external-state-dir"

        # 2. Core Factory Snapshot & Durable Raw Note Creation
        st, body = _req(f"{base}/api/factory/snapshot")
        assert st == 200 and json.loads(body)["ok"] is True

        st, body = _req(f"{base}/api/factory/raw-note", method="POST", payload={"title": "Demanda E2E Teste", "folder": "piloto", "content": "Regra de teste"})
        assert st == 201
        note_res = json.loads(body)
        assert note_res["ok"] is True and note_res["persistenceMode"] == "external-state-dir"
        assert (tmp_path / "durable_state" / note_res["path"]).exists()

        # 2b. Verify round-trip hydration of saved raw note in /api/factory/snapshot
        st, snap_after = _req(f"{base}/api/factory/snapshot")
        assert st == 200
        snap_data = json.loads(snap_after)
        assert any(n["path"] == note_res["path"] and n.get("source") == "state-dir" for n in snap_data.get("rawNotes", []))
        assert snap_data.get("ucVolumeHydratedNotes") == 0

        # 3. Assessment Backlog & Dependency Protection (human-in-the-loop)
        st, body = _req(f"{base}/api/assessment/backlog")
        assert st == 200
        backlog = json.loads(body)
        assert len(backlog["kpi_portfolio"]) == 9

        st, body = _req(
            f"{base}/api/assessment/decisions",
            method="POST",
            payload={"portfolioDecisions": [{"measure": "Net Revenue", "decision": "retire"}], "improvementDecisions": []},
        )
        assert st == 200
        dec_res = json.loads(body)
        assert dec_res["ok"] is True
        assert any("Protegido: Net Revenue" in w for w in dec_res["warnings"])

        # 4. Ontology Summary + PT-BR Resolution
        st, body = _req(f"{base}/api/ontology/summary")
        assert st == 200
        onto = json.loads(body)
        assert onto["readiness"]["genie_readiness_score"] == 100

        st, body = _req(f"{base}/api/ontology/resolve", method="POST", payload={"query": "receita líquida por país"})
        onto_sql = json.loads(body)
        assert st == 200 and "MEASURE" in (onto_sql.get("governed_sql") or onto_sql.get("generated_sql") or "")

        # 5. Universal Power BI Studio (Capabilities + Create + Layout-Lock + 4 Templates)
        st, cap_body = _req(f"{base}/api/pbi-universal/capabilities")
        assert st == 200
        cap_data = json.loads(cap_body)
        assert cap_data["ok"] is True and cap_data["pbixray_installed"] is True

        st, body = _req(f"{base}/api/pbi-universal/create", method="POST", payload={"project_name": "E2ECriado"})
        assert st == 200 and json.loads(body)["strict_gate_passed"] is True

        st, body = _req(f"{base}/api/pbi-universal/edit-preserve", method="POST", payload={"name": "KPI_E2E_Lock", "expression": "DIVIDE([Net Revenue], [Gross Revenue], 0)"})
        assert st == 200
        lock_res = json.loads(body)
        assert lock_res["ok"] is True and lock_res["layout_lock_passed"] is True and lock_res["original_visuals_touched"] == 0

        for style in ("mirror", "executive-clean", "operational-drilldown", "dark-databricks"):
            st, html_body = _req(f"{base}/api/pbi-universal/template-preview?style={style}&format=html")
            assert st == 200 and b"<!doctype html>" in html_body.lower()
            st, react_body = _req(f"{base}/api/pbi-universal/template-preview?style={style}&format=react")
            expected_fn = "PowerBiCanvasMirror" if style == "mirror" else "OrdersExecutiveDashboard"
            assert st == 200 and expected_fn in json.loads(react_body)["content"]

        # 5b. Read-only Windows SSAS / XMLA DAX Probe API + Ground Truth Visual Comparator + Setup PS1 + PR Proposal
        st, probe_body = _req(f"{base}/api/pbi-universal/dax-probe", method="POST", payload={"dateStart": "2026-01-01", "dateEnd": "2026-11-11"})
        assert st == 200
        probe_data = json.loads(probe_body)
        assert probe_data["ok"] is True and "DATE(2026, 1, 1)" in probe_data["dax_query"]

        st, ps1_body = _req(f"{base}/api/setup-windows.ps1")
        assert st == 200 and b"Setup Windows" in ps1_body

        st, pr_body = _req(f"{base}/api/factory/propose-pr", method="POST", payload={"title": "feat(test): PR proposal"})
        assert st == 200 and json.loads(pr_body)["ok"] is True and "gh pr create" in json.loads(pr_body)["ghPrCommand"]

        # Mismatch block check (single-currency BR)
        st, mm_body = _req(
            f"{base}/api/pbi-universal/compare-ground-truth",
            method="POST",
            payload={"origin": {"filter_context": {"date_start": "2026-01-01", "date_end": "2026-11-11"}, "metrics": {"Net Revenue": 486000}}, "targetCountry": "BR", "targetDateStart": "", "targetDateEnd": ""},
        )
        assert st == 200 and json.loads(mm_body)["error_code"] == "FILTER_CONTEXT_MISMATCH"

        # Matched 0.0% parity check (single-currency BR in 2026: Gross=540000, Net=486000, Orders=1420)
        st, ok_body = _req(
            f"{base}/api/pbi-universal/compare-ground-truth",
            method="POST",
            payload={"origin": {"filter_context": {"date_start": "2026-01-01", "date_end": "2026-11-11"}, "metrics": {"Gross Revenue": 540000, "Net Revenue": 486000, "Completed Orders": 1420}}, "targetCountry": "BR", "targetDateStart": "2026-01-01", "targetDateEnd": "2026-11-11"},
        )
        ok_cmp = json.loads(ok_body)
        assert st == 200 and ok_cmp["ok"] is True and ok_cmp["max_diff_pct"] == 0.0

        # 6. User Playbook HTML route
        st, pb_body = _req(f"{base}/user-playbook")
        assert st == 200 and b"Guia" in pb_body
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
