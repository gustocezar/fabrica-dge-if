"""Rodada 5 — B5 (TDD):
1. `scripts/intake-inventory.py` suporta `--inventory-file <path>` em `scan`, `delta-brief` e
   `mark-processed` para gravar e ler `.intake-inventory.json` em `STATE_DIR` (fora do pacote
   efêmero do Databricks App).
2. Simulação de redeploy: marcar uma nota como processada com `--inventory-file <STATE_DIR>/...`,
   substituir a pasta do pacote do app por um diretório limpo mantendo o mesmo `STATE_DIR`, e
   comprovar que a nota continua `UNCHANGED` (não volta como `NEW`).
3. `apps/factory_portal/server/index.mjs` passa `--inventory-file` dentro de `STATE_DIR` tanto
   em `intake-scan` quanto em `intake-mark` quando `STATE_DIR !== REPO_ROOT`.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
INTAKE_SCRIPT = REPO_ROOT / "scripts" / "intake-inventory.py"
PORTAL_SERVER = REPO_ROOT / "apps" / "factory_portal" / "server" / "index.mjs"


def test_b5_inventory_persists_in_state_dir_across_simulated_redeploy(tmp_path: Path) -> None:
    state_dir = tmp_path / "persistent_state_volume"
    state_raw = state_dir / "docs" / "raw_notes"
    state_raw.mkdir(parents=True)
    state_inv = state_raw / ".intake-inventory.json"
    (state_raw / "cloud-demand.md").write_text("# Demanda criada no Portal cloud\n", encoding="utf-8")

    # Deploy 1: pacote efêmero v1
    pkg_v1 = tmp_path / "app_pkg_v1"
    (pkg_v1 / "docs" / "raw_notes").mkdir(parents=True)
    (pkg_v1 / "docs" / "raw_notes" / "repo-note.md").write_text("# Nota versionada\n", encoding="utf-8")

    # Marcar como processada gravando inventário no STATE_DIR
    mark = subprocess.run(
        [
            sys.executable,
            str(INTAKE_SCRIPT),
            "mark-processed",
            "--repo-root",
            str(pkg_v1),
            "--extra-dir",
            str(state_raw),
            "--inventory-file",
            str(state_inv),
            "--contract",
            "IW-CLOUD-01",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert mark.returncode == 0, f"mark-processed com --inventory-file falhou: {mark.stderr}\n{mark.stdout}"
    assert state_inv.exists(), "Inventário deveria ter sido gravado em STATE_DIR"
    assert not (pkg_v1 / "docs" / "raw_notes" / ".intake-inventory.json").exists(), (
        "Inventário NÃO deve ser gravado dentro do pacote efêmero do app quando --inventory-file é informado"
    )

    # Deploy 2: novo pacote efêmero v2 limpo (sem .intake-inventory.json dentro do pacote), mesmo STATE_DIR
    pkg_v2 = tmp_path / "app_pkg_v2"
    (pkg_v2 / "docs" / "raw_notes").mkdir(parents=True)
    (pkg_v2 / "docs" / "raw_notes" / "repo-note.md").write_text("# Nota versionada\n", encoding="utf-8")

    scan = subprocess.run(
        [
            sys.executable,
            str(INTAKE_SCRIPT),
            "scan",
            "--repo-root",
            str(pkg_v2),
            "--extra-dir",
            str(state_raw),
            "--inventory-file",
            str(state_inv),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert scan.returncode == 0, f"scan pós-redeploy falhou: {scan.stderr}"
    payload = json.loads(scan.stdout)
    assert payload["counts"]["new"] == 0, (
        f"Após redeploy mantendo STATE_DIR, notas já processadas voltaram como NEW: {payload}"
    )
    assert payload["counts"]["unchanged"] == 2, payload


def test_b5_portal_server_passes_inventory_file_in_state_dir() -> None:
    src = PORTAL_SERVER.read_text(encoding="utf-8")
    assert "--inventory-file" in src, (
        "apps/factory_portal/server/index.mjs deve passar --inventory-file em STATE_DIR para intake-scan e intake-mark"
    )
    assert ".intake-inventory.json" in src
