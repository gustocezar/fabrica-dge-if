"""Rodada 2 — B6 (TDD): NODE-006 e NODE-007 devem possuir evidência gerada pela CLI `dge evidence run` preservando as anteriores."""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEM2_EVD = REPO_ROOT / "delivery-graph" / "demands" / "DEM-002" / "evidence"


def _check_cli_generated_evidence(node_id: str, expected_stdout_substring: str) -> str:
    evd_dir = DEM2_EVD / node_id
    manifest = json.loads((evd_dir / "evidence.json").read_text(encoding="utf-8"))
    items = manifest.get("items", [])
    ids = [i["id"] for i in items]
    # Evidências anteriores não podem ter sido apagadas
    assert "EVD-001" in ids and "EVD-002" in ids, f"{node_id}: evidências anteriores devem ser preservadas ({ids})"

    cli_items = []
    for item in items:
        if item["id"] in ("EVD-001", "EVD-002"):
            continue
        art_path = evd_dir / item["artifact"]
        assert art_path.exists(), f"{node_id}/{item['id']}: artefato ausente {art_path}"
        art = json.loads(art_path.read_text(encoding="utf-8"))
        # Formato exato gerado pela CLI `npx dge evidence run`
        if (
            art.get("kind") == "command"
            and isinstance(art.get("command"), list)
            and "stderr" in art
            and "created_at" in art
            and isinstance(art.get("artifacts"), list)
            and art.get("exit_code") == 0
            and expected_stdout_substring in str(art.get("stdout", ""))
        ):
            cli_items.append((item, art))

    assert cli_items, (
        f"{node_id}: nenhuma evidência nova gerada pela CLI `dge evidence run` encontrada com saída real "
        f"contendo '{expected_stdout_substring}'"
    )
    return str(cli_items[-1][0]["created_at"])


def test_b6_node_006_and_node_007_have_real_dge_cli_evidences_with_distinct_timestamps():
    ts_6 = _check_cli_generated_evidence("NODE-006", "passed")
    ts_7 = _check_cli_generated_evidence("NODE-007", "built in")
    assert ts_6 != ts_7, f"Timestamps das duas execuções reais não devem ser idênticos: {ts_6} vs {ts_7}"
