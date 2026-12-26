"""Rodada 3 — B5 (TDD): deploy-databricks-app.sh deve compilar apps/orders_bi_app e falhar com exit != 0 se dist não existir."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEPLOY_SCRIPT = REPO_ROOT / "apps" / "factory_portal" / "deploy-databricks-app.sh"


def test_b5_deploy_script_builds_orders_bi_app_and_fails_when_dist_missing(tmp_path: Path):
    txt = DEPLOY_SCRIPT.read_text(encoding="utf-8")
    assert "npm run build" in txt and "orders_bi_app" in txt, (
        "deploy-databricks-app.sh deve compilar apps/orders_bi_app dentro do deploy"
    )
    proc_syntax = subprocess.run(["bash", "-n", str(DEPLOY_SCRIPT)], check=False, capture_output=True, text=True)
    assert proc_syntax.returncode == 0, f"Erro de sintaxe em deploy-databricks-app.sh: {proc_syntax.stderr}"

    # Teste comportamental: em um repo temporário SEM apps/orders_bi_app/dist, o script DEVE abortar com exit != 0
    fake_repo = tmp_path / "repo"
    portal = fake_repo / "apps" / "factory_portal"
    for sub in ("server", "public", "config"):
        (portal / sub).mkdir(parents=True, exist_ok=True)
    for fname in ("app.yaml", "databricks.yml", "requirements.txt"):
        (portal / fname).write_text("placeholder: true\n", encoding="utf-8")
    shutil.copy2(DEPLOY_SCRIPT, portal / "deploy-databricks-app.sh")
    (fake_repo / "apps" / "orders_bi_app").mkdir(parents=True, exist_ok=True)
    # Propositalmente SEM dist/index.html e pulando npm build para simular ausência de dist
    res = subprocess.run(
        ["bash", str(portal / "deploy-databricks-app.sh"), "dev", "nonexistent-profile"],
        cwd=str(fake_repo),
        env={"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "SKIP_BI_BUILD": "1"},
        check=False,
        capture_output=True,
        text=True,
    )
    assert res.returncode != 0, "deploy-databricks-app.sh deveria falhar quando apps/orders_bi_app/dist está ausente"
    assert "dist" in (res.stderr + res.stdout).lower(), f"Mensagem de erro sem referência a dist: {res.stderr}"
