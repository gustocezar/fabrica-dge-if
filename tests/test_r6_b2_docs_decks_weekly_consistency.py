"""TDD tests for Rodada 6 B2: Weekly status accepted->done transition, Genie validated_at reading, and deck/apresentacoes alignment."""

from __future__ import annotations

import importlib.util
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
WEEKLY_SCRIPT = REPO_ROOT / "scripts" / "generate-weekly-status.py"
ARCH_DIR = REPO_ROOT / "docs" / "architecture"
PARENT_APRES = REPO_ROOT.parent / "apresentacoes"


def _load_weekly():
    spec = importlib.util.spec_from_file_location("gen_weekly_r6_b2", WEEKLY_SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_r6_b2_genie_proof_reads_validated_at_and_does_not_claim_expired() -> None:
    mod = _load_weekly()
    # Proof was validated at 2027-01-01T00:04:54Z -> at 2027-01-01T15:00:00Z it MUST be valid (not expired)
    check_now = datetime(2027, 1, 1, 15, 0, 0, tzinfo=UTC)
    gp = mod._inspect_genie_proof(REPO_ROOT, check_now)
    assert gp["present"] is True
    assert gp["ok"] is True
    assert gp["expired"] is False, f"_inspect_genie_proof ignorou validated_at: {gp}"
    assert gp["days_left"] > 5.0


def test_r6_b2_edd_accepted_tasks_transition_to_done_in_weekly_status(tmp_path: Path) -> None:
    mod = _load_weekly()
    (tmp_path / "tasks").mkdir(parents=True)
    (tmp_path / "tasks" / "T-20270101-acc.md").write_text(
        "---\nid: T-20270101-acc\ntitle: Accepted task\nstatus: ready\naccepted: true\n---\n",
        encoding="utf-8",
    )
    (tmp_path / "tasks" / "T-20270101-open.md").write_text(
        "---\nid: T-20270101-open\ntitle: Open task\nstatus: ready\n---\n",
        encoding="utf-8",
    )
    (tmp_path / "tasks" / "_state.yaml").write_text(
        "tasks:\n"
        "  - id: T-20270101-acc\n    path: tasks/T-20270101-acc.md\n    status: ready\n"
        "  - id: T-20270101-open\n    path: tasks/T-20270101-open.md\n    status: ready\n",
        encoding="utf-8",
    )
    nodes = mod.load_edd_tasks(tmp_path)
    by_id = {n["id"]: n for n in nodes}
    assert by_id["T-20270101-acc"]["status"] == "done", (
        "Task-Spec com accepted: true deve transicionar para status='done' no relatório semanal"
    )
    assert by_id["T-20270101-open"]["status"] == "ready"


def test_r6_b2_decks_and_apresentacoes_have_no_stale_acceptance_contradictions() -> None:
    forbidden = [
        "accepted: false",
        "aguardando revisão de uma segunda pessoa",
        "aceite independente pendente",
    ]
    checked_dirs = [ARCH_DIR]
    if PARENT_APRES.exists():
        checked_dirs.append(PARENT_APRES)

    for folder in checked_dirs:
        for fname in (
            "02-fluxo-entrega-edd-converge.html",
            "04-modulos-conversas-comandos-e-resultados.html",
            "05-visao-executiva-sem-codigo-modulos-e-fluxos.html",
        ):
            fpath = folder / fname
            if not fpath.exists():
                continue
            txt = fpath.read_text(encoding="utf-8").lower()
            found = [phrase for phrase in forbidden if phrase in txt]
            assert not found, f"{fpath} ainda contém contradição sobre aceite: {found}"
            assert "autoaceite autorizado" in txt, (
                f"{fpath} deve declarar explicitamente o modelo de 'autoaceite autorizado'"
            )


def test_r6_b2_latest_weekly_report_is_consistent_with_repo_state() -> None:
    latest_md = (REPO_ROOT / "docs" / "reports" / "weekly" / "latest-technical-status.md").read_text(
        encoding="utf-8"
    )
    if (REPO_ROOT / "delivery-graph" / "graph.json").exists():
        assert "Executar validação ao vivo da Genie" not in latest_md, (
            "Status semanal DGE-IF ainda pede renovação da prova da Genie já renovada"
        )
    else:
        assert "1/46 tarefas" not in latest_md, "Status semanal EDD ainda mostra 1/46 (2%) defasado"
