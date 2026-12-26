"""Item 12 (TDD): Ano 2026 não pode ficar fixo no YTD (Portal e Orders BI App)."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PORTAL_SERVER = REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs"
BI_APP_SERVER = REPO_ROOT / "apps" / "orders_bi_app" / "server" / "index.mjs"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _run_node_eval(script: str) -> dict:
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Node eval failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    return json.loads(proc.stdout)


def test_local_all_year_uses_latest_year_2027_in_portal_and_bi_app():
    for server_path in (PORTAL_SERVER, BI_APP_SERVER):
        js = f"""
import {{ queryLocalParityMetricView, GOLD_ROWS }} from {json.dumps(server_path.as_uri())};
const rowsWith2027 = [
  ...GOLD_ROWS,
  {{ order_date: '2027-01-10', order_year: 2027, country_code: 'BR', completed_orders: 100, gross_revenue: 50000, net_revenue: 45000 }},
  {{ order_date: '2027-02-15', order_year: 2027, country_code: 'US', completed_orders: 50, gross_revenue: 30000, net_revenue: 27000 }},
];
const res2027 = queryLocalParityMetricView('ALL', 'ALL', null, '', '', rowsWith2027);
const res2027Br = queryLocalParityMetricView('BR', 'ALL', null, '', '', rowsWith2027);
const resCurrent = queryLocalParityMetricView('ALL', 'ALL');
const resCurrentBr = queryLocalParityMetricView('BR', 'ALL');
console.log(JSON.stringify({{ res2027, res2027Br, resCurrent, resCurrentBr }}));
"""
        out = _run_node_eval(js)
        r27 = out["res2027"]
        r27_br = out["res2027Br"]
        rcur = out["resCurrent"]
        rcur_br = out["resCurrentBr"]

        assert r27["ytdYear"] == 2027, f"{server_path.name}: expected ytdYear=2027, got {r27.get('ytdYear')}"
        assert r27["mixedCurrencies"] is True and r27["summary"]["netRevenueYtd"] is None
        by_ccy_27 = {c["currency"]: c["netRevenueYtd"] for c in r27["byCurrency"]}
        assert by_ccy_27["BRL"] == 45000 and by_ccy_27["USD"] == 27000
        assert r27_br["ytdYear"] == 2027 and r27_br["summary"]["netRevenueYtd"] == 45000
        assert "2027" in r27["periodLabel"], f"{server_path.name}: expected 2027 in periodLabel, got {r27['periodLabel']}"

        # Com dados atuais (2025-2026), o resultado por moeda não muda
        assert rcur["ytdYear"] == 2026
        assert rcur_br["ytdYear"] == 2026 and rcur_br["summary"]["netRevenueYtd"] == 486000
        assert "2026" in rcur["periodLabel"]


def test_live_metric_view_discovers_latest_year_2027_with_filters():
    captured_sqls: list[str] = []

    class _MockDatabricksHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            stmt = body.get("statement", "")
            captured_sqls.append(stmt)
            if "MAX(" in stmt.upper() and "ORDER YEAR" in stmt.upper():
                rows = [["2025", "2027"]]
            elif "NET REVENUE YTD" in stmt.upper():
                assert "`Order Year` = 2027" in stmt, f"YTD query used wrong year: {stmt}"
                rows = [["2027-02-15", "72000"]]
            else:
                rows = [["BR", "50000", "45000", "100", "450", "0.9"]]
            payload = {"status": {"state": "SUCCEEDED"}, "result": {"data_array": rows}}
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    mock_port = _free_port()
    mock_srv = HTTPServer(("127.0.0.1", mock_port), _MockDatabricksHandler)
    t = threading.Thread(target=mock_srv.serve_forever, daemon=True)
    t.start()

    try:
        for server_path, extra_qs in (
            (PORTAL_SERVER, "country=BR&year=ALL&dateStart=2027-01-01&dateEnd=2027-03-01"),
            (BI_APP_SERVER, "country=BR&year=ALL"),
        ):
            captured_sqls.clear()
            app_port = _free_port()
            env = {
                **os.environ,
                "HOST": "127.0.0.1",
                "PORT": str(app_port),
                "DATABRICKS_HOST": f"http://127.0.0.1:{mock_port}",
                "DATABRICKS_WAREHOUSE_ID": "wh-test-123",
                "DATABRICKS_TOKEN": "tok-test-dummy",
            }
            proc = subprocess.Popen(
                ["node", str(server_path)],
                cwd=str(REPO_ROOT),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            try:
                for _ in range(30):
                    try:
                        with urllib.request.urlopen(f"http://127.0.0.1:{app_port}/api/health", timeout=2) as r:
                            if r.status == 200:
                                break
                    except (OSError, urllib.error.URLError):
                        time.sleep(0.1)
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{app_port}/api/metric-view/orders_executive?{extra_qs}",
                    timeout=5,
                ) as resp:
                    assert resp.status == 200
                    data = json.loads(resp.read().decode("utf-8"))
                assert data["ytdYear"] == 2027, f"{server_path.name}: expected ytdYear=2027, got {data.get('ytdYear')}"
                assert data["summary"]["netRevenueYtd"] == 72000
                assert "2027" in data["periodLabel"]
                max_sql = [s for s in captured_sqls if "MAX(" in s.upper() and "ORDER YEAR" in s.upper()]
                assert max_sql, f"{server_path.name}: did not query MAX(Order Year) from Metric View"
                assert "`Country Code` = 'BR'" in max_sql[0]
                if "dateStart=2027-01-01" in extra_qs:
                    assert "DATE '2027-01-01'" in max_sql[0] and "DATE '2027-03-01'" in max_sql[0]
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
    finally:
        mock_srv.shutdown()
