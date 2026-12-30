"""Rodada 4 — B1 & B2 (TDD):
B1: Registro retroativo honesto das Rodadas 1-3 em docs/RETROACTIVE-WORK-LEDGER.md (sem simular aprovação prévia).
B2: scripts/validate-factory-flow-gate.py reprova mudanças em src/, resources/, apps/ ou ontology/
    sem demanda/contrato aprovado (DGE-IF) ou Task-Spec validada (EDD), aceitando FLOW-WAIVER: com justificativa,
    e está integrado nos workflows de CI (junto com validação de todas as tarefas no EDD).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
FLOW_GATE_SCRIPT = REPO_ROOT / "scripts" / "validate-factory-flow-gate.py"
LEDGER_PATH = REPO_ROOT / "docs" / "RETROACTIVE-WORK-LEDGER.md"


def test_b1_retroactive_work_ledger_exists_and_is_honest():
    assert LEDGER_PATH.exists(), "docs/RETROACTIVE-WORK-LEDGER.md deve registrar Rodadas 1-3 como retroativas"
    txt = LEDGER_PATH.read_text(encoding="utf-8")
    assert "retroativo" in txt.lower()
    assert "Rodada 1" in txt and "Rodada 2" in txt and "Rodada 3" in txt
    assert "sem simulação de aprovação prévia" in txt.lower()


def test_b2_flow_gate_rejects_code_change_without_demand_task_or_waiver():
    assert FLOW_GATE_SCRIPT.exists(), "scripts/validate-factory-flow-gate.py não existe"
    proc = subprocess.run(
        [
            sys.executable,
            str(FLOW_GATE_SCRIPT),
            "--repo-root",
            str(REPO_ROOT),
            "--changed-files",
            "src/databricks_factory/quality/dq_runner.py",
            "--commit-message",
            "fix: quick tweak without demand or task",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0, f"Gate de fluxo deveria reprovar mudança sem demanda/tarefa: {proc.stdout}\n{proc.stderr}"
    payload = json.loads(proc.stdout)
    assert payload["ok"] is False


def test_b2_flow_gate_passes_with_existing_approved_demand_or_task_or_waiver():
    assert FLOW_GATE_SCRIPT.exists(), "scripts/validate-factory-flow-gate.py não existe"
    is_dge = (REPO_ROOT / "delivery-graph" / "graph.json").exists()
    if is_dge:
        args = ["--demand-id", "DEM-003"]
    else:
        args = ["--task-id", "T-20261226-r4-a1-a2-dq-brl-completeness"]

    proc_ok = subprocess.run(
        [
            sys.executable,
            str(FLOW_GATE_SCRIPT),
            "--repo-root",
            str(REPO_ROOT),
            "--changed-files",
            "src/databricks_factory/quality/dq_runner.py",
            *args,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_ok.returncode == 0, f"Gate falhou com demanda/tarefa válida: {proc_ok.stdout}\n{proc_ok.stderr}"
    assert json.loads(proc_ok.stdout)["ok"] is True

    # Exceção com arquivo estruturado FLOW-WAIVER-FILE (substitui FLOW-WAIVER solto na Rodada 5 B1)
    import tempfile
    from datetime import date, timedelta

    with tempfile.TemporaryDirectory() as tmp:
        tmp_repo = Path(tmp)
        (tmp_repo / "docs" / "flow-waivers").mkdir(parents=True)
        waiver_rel = "docs/flow-waivers/W-test-b2.yaml"
        (tmp_repo / waiver_rel).write_text(
            f"reason: Emergency timeout fix approved by lead\n"
            f"owner: data-platform-leads\n"
            f"expires_on: '{(date.today() + timedelta(days=3)).isoformat()}'\n"
            f"files:\n"
            f"  - resources/orders_quality_job.job.yml\n",
            encoding="utf-8",
        )
        proc_waiver = subprocess.run(
            [
                sys.executable,
                str(FLOW_GATE_SCRIPT),
                "--repo-root",
                str(tmp_repo),
                "--changed-files",
                "resources/orders_quality_job.job.yml",
                "--commit-message",
                f"hotfix: emergency timeout FLOW-WAIVER-FILE: {waiver_rel}",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc_waiver.returncode == 0, f"Gate deveria aceitar FLOW-WAIVER-FILE estruturado: {proc_waiver.stdout}"
        assert json.loads(proc_waiver.stdout)["waived"] is True


def test_b2_ci_workflow_enforces_flow_gate_and_task_validation():
    wf_dir = REPO_ROOT / ".github" / "workflows"
    ci_files = [wf_dir / "ci-dge-if.yml", wf_dir / "ci-edd.yml"]
    ci_path = next(p for p in ci_files if p.exists())
    txt = ci_path.read_text(encoding="utf-8")
    assert "validate-factory-flow-gate.py" in txt, f"{ci_path.name} deve executar scripts/validate-factory-flow-gate.py"
    if ci_path.name == "ci-edd.yml":
        assert "taskspec validate" in txt, "ci-edd.yml deve executar taskspec validate sobre todas as tarefas em tasks/"
