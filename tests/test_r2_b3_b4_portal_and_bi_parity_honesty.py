"""Rodada 2 — B3 & B4 (TDD): remover 112/112 fixo do Portal/docs, expirar prova >7d nos apps e rotular paridade de amostra no orders_bi_app."""

from __future__ import annotations

import json
import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PORTAL_SERVER = REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs"
PORTAL_HTML = REPO_ROOT / "apps" / "factory_portal" / "public" / "index.html"
BI_SERVER = REPO_ROOT / "apps" / "orders_bi_app" / "server" / "index.mjs"
BI_TSX = REPO_ROOT / "apps" / "orders_bi_app" / "src" / "App.tsx"


def _eval_node(js: str, extra_env: dict[str, str] | None = None) -> dict:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", js],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def test_b3_no_hardcoded_112_in_portal_playbook_or_architecture_docs():
    html = PORTAL_HTML.read_text(encoding="utf-8")
    assert "|| 112" not in html, "Portal não pode usar fallback fixo '|| 112'"
    assert "five_way_total_comparisons" not in html, "Portal não pode ler campo removido five_way_total_comparisons"
    assert "local_four_way_comparisons" in html and "live_genie_comparisons" in html, (
        "Portal deve exibir comparações locais (4-way) e ao vivo (Genie) separadamente"
    )

    playbook = (REPO_ROOT / "docs" / "USER-PLAYBOOK.md").read_text(encoding="utf-8")
    assert "112/112" not in playbook, "docs/USER-PLAYBOOK.md não deve conter '112/112'"

    for arch_file in sorted((REPO_ROOT / "docs" / "architecture").glob("*.html")):
        txt = arch_file.read_text(encoding="utf-8")
        assert "112/112" not in txt, f"{arch_file.name} não deve conter '112/112'"


def test_b4_portal_and_bi_app_reject_expired_and_future_parity_proofs(tmp_path: Path):
    expired_proof = tmp_path / "expired.json"
    expired_proof.write_text(
        json.dumps({
            "ok": True,
            "validated_at": (datetime.now(UTC) - timedelta(days=10)).isoformat(),
            "local_four_way_comparisons": 115,
            "live_genie_comparisons": 9,
            "genie_max_diff_pct": 0.0,
        }),
        encoding="utf-8",
    )
    future_proof = tmp_path / "future.json"
    future_proof.write_text(
        json.dumps({
            "ok": True,
            "validated_at": "2030-01-01T00:00:00+00:00",
            "local_four_way_comparisons": 115,
            "live_genie_comparisons": 9,
        }),
        encoding="utf-8",
    )
    fresh_proof = tmp_path / "fresh.json"
    fresh_proof.write_text(
        json.dumps({
            "ok": True,
            "validated_at": datetime.now(UTC).isoformat(),
            "local_four_way_comparisons": 115,
            "live_genie_comparisons": 9,
        }),
        encoding="utf-8",
    )

    for server_path, fn_name in (
        (PORTAL_SERVER, "loadLatestParityProof"),
        (BI_SERVER, "getParityReport"),
    ):
        exp = _eval_node(
            f"import {{ {fn_name} }} from {json.dumps(server_path.as_uri())}; console.log(JSON.stringify({fn_name}()));",
            {"PARITY_PROOF_PATH": str(expired_proof)},
        )
        assert exp["passed"] is False, f"{server_path.name}: prova de 10 dias deveria reprovar: {exp}"
        assert exp.get("expired") is True and exp.get("status") == "EXPIRED"

        fut = _eval_node(
            f"import {{ {fn_name} }} from {json.dumps(server_path.as_uri())}; console.log(JSON.stringify({fn_name}()));",
            {"PARITY_PROOF_PATH": str(future_proof)},
        )
        assert fut["passed"] is False, f"{server_path.name}: prova futura (2030) deveria reprovar: {fut}"
        assert fut.get("status") == "FUTURE_TIMESTAMP"

        ok = _eval_node(
            f"import {{ {fn_name} }} from {json.dumps(server_path.as_uri())}; console.log(JSON.stringify({fn_name}()));",
            {"PARITY_PROOF_PATH": str(fresh_proof)},
        )
        assert ok["passed"] is True and ok.get("expired") is False and ok.get("status") == "VALID"


def test_b4_orders_bi_app_labels_sample_data_parity_and_expired_status():
    out = _eval_node(
        f"import {{ getParityReport }} from {json.dumps(BI_SERVER.as_uri())}; console.log(JSON.stringify(getParityReport()));",
        {"PARITY_PROOF_PATH": ""},
    )
    assert out.get("datasetScope") == "sample-data", f"Paridade local deve sinalizar datasetScope='sample-data': {out}"

    tsx = BI_TSX.read_text(encoding="utf-8")
    assert "sample-data" in tsx and "dados de exemplo" in tsx.lower(), (
        "orders_bi_app/src/App.tsx deve identificar paridade sobre dados de exemplo quando KPIs forem ao vivo"
    )
    assert "EXPIRED" in tsx or "EXPIRADA" in tsx, "orders_bi_app/src/App.tsx deve exibir status de prova expirada"

    html = PORTAL_HTML.read_text(encoding="utf-8")
    assert "d.parity.status" in html or "d.parity.expired" in html, (
        "factory_portal/public/index.html deve refletir status/expiração da prova de paridade"
    )
