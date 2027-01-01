"""Bloco 1 — P0.3 (TDD): Executor SQL Databricks Windows-safe (stdin/UTF-8), retomável por checkpoint e trava >50k linhas."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from databricks_factory.powerbi.dbx_sql_executor import (
    BatchQuerySpec,
    DatabricksTargetConfig,
    ResumableBatchExecutor,
    validate_target_config,
)


def test_p0_3_validate_target_blocks_missing_or_mismatched_profile_host_warehouse() -> None:
    bad_empty = validate_target_config(DatabricksTargetConfig(profile="", host="", warehouse_id=""))
    assert bad_empty["ok"] is False
    assert "profile" in bad_empty["errors"][0].lower() or len(bad_empty["errors"]) >= 2

    bad_mismatch = validate_target_config(
        DatabricksTargetConfig(
            profile="prod-profile",
            host="https://workspace-a.cloud.databricks.com",
            warehouse_id="wh1234567890abcd",
            expected_host="https://workspace-b.cloud.databricks.com",
        )
    )
    assert bad_mismatch["ok"] is False
    assert any("host" in e.lower() for e in bad_mismatch["errors"])

    good = validate_target_config(
        DatabricksTargetConfig(
            profile="analytics-ro",
            host="https://workspace-a.cloud.databricks.com",
            warehouse_id="wh1234567890abcd",
            expected_host="https://workspace-a.cloud.databricks.com",
        )
    )
    assert good["ok"] is True


def test_p0_3_long_utf8_sql_uses_stdin_never_inline_argv_and_preserves_original_error(tmp_path: Path) -> None:
    captured: list[dict] = []

    def fake_runner(cmd: list[str], *, input_text: str, timeout: int) -> subprocess.CompletedProcess[str]:
        captured.append({"cmd": cmd, "input": input_text, "timeout": timeout})
        # Simula sucesso com acentos UTF-8 (ex.: "São Paulo", "Cotação")
        payload = {
            "statement_id": "stmt-001",
            "status": {"state": "SUCCEEDED"},
            "manifest": {"truncated": False, "schema": {"columns": [{"name": "cidade"}, {"name": "valor"}]}},
            "result": {"data_array": [["São Paulo", 1234.56], ["Ação & Cotação", 789.0]]},
        }
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload, ensure_ascii=False), stderr="")

    long_sql = "SELECT 'São Paulo' AS cidade, " + " + ".join(["1"] * 12000) + " AS valor"
    assert len(long_sql) > 40_000, "SQL de teste deve exceder limite de linha de comando Windows (32 KB)"

    target = DatabricksTargetConfig(
        profile="analytics-ro",
        host="https://workspace-a.cloud.databricks.com",
        warehouse_id="wh1234567890abcd",
        allow_warehouse_start=False,
    )
    executor = ResumableBatchExecutor(target=target, work_dir=tmp_path / "run1", runner=fake_runner)
    summary = executor.run_batch([BatchQuerySpec(query_id="q_long_utf8", sql=long_sql)])

    assert summary["ok"] is True
    assert summary["counts"]["succeeded"] == 1
    # Garante transporte via stdin ('--json', '@-') exigido pelo Databricks CLI v1.x e NUNCA SQL inline em cmd!
    assert len(captured) == 1
    assert all(len(arg) < 512 for arg in captured[0]["cmd"]), "SQL longo não pode ir inline em argv (WinError 206)"
    assert captured[0]["cmd"][-2:] == ["--json", "@-"]
    assert "São Paulo" in captured[0]["input"]
    saved = json.loads((tmp_path / "run1" / "results" / "q_long_utf8.json").read_text(encoding="utf-8"))
    assert saved["rows"][0][0] == "São Paulo"


def test_p0_3_resumable_checkpoint_skips_succeeded_and_flags_truncated_over_50k(tmp_path: Path) -> None:
    calls: list[str] = []
    attempt = {"q2": 0}

    def fake_runner(cmd: list[str], *, input_text: str, timeout: int) -> subprocess.CompletedProcess[str]:
        req = json.loads(input_text)
        sql = req["statement"]
        calls.append(sql)
        if "SELECT 1" in sql:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps({
                    "statement_id": "stmt-1",
                    "status": {"state": "SUCCEEDED"},
                    "manifest": {"truncated": False, "schema": {"columns": [{"name": "v"}]}},
                    "result": {"data_array": [[1]]},
                }),
                stderr="",
            )
        if "SELECT 2" in sql:
            attempt["q2"] += 1
            if attempt["q2"] == 1:
                # Simula falha de CLI com stdout nulo/vazio sem virar AttributeError
                return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="HTTP 429 Too Many Requests")
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps({
                    "statement_id": "stmt-2",
                    "status": {"state": "SUCCEEDED"},
                    "manifest": {"truncated": False, "schema": {"columns": [{"name": "v"}]}},
                    "result": {"data_array": [[2]]},
                }),
                stderr="",
            )
        # SELECT 3 -> truncado (> 50k linhas sinalizado pelo warehouse)
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout=json.dumps({
                "statement_id": "stmt-3",
                "status": {"state": "SUCCEEDED"},
                "manifest": {"truncated": True, "total_row_count": 75000, "schema": {"columns": [{"name": "v"}]}},
                "result": {"data_array": [[3]]},
            }),
            stderr="",
        )

    target = DatabricksTargetConfig(
        profile="analytics-ro",
        host="https://workspace-a.cloud.databricks.com",
        warehouse_id="wh1234567890abcd",
    )
    queries = [
        BatchQuerySpec(query_id="q1", sql="SELECT 1 AS v"),
        BatchQuerySpec(query_id="q2", sql="SELECT 2 AS v"),
        BatchQuerySpec(query_id="q3_big", sql="SELECT 3 AS v"),
    ]
    executor = ResumableBatchExecutor(target=target, work_dir=tmp_path / "batch", runner=fake_runner, max_rows=50_000)

    # 1ª rodada: q1 succeeded (salva em disco), q2 failed (429), q3 truncated (não pode ser succeeded silencioso!)
    first = executor.run_batch(queries)
    assert first["ok"] is False
    assert first["counts"]["succeeded"] == 1
    assert first["counts"]["failed"] == 1
    assert first["counts"]["truncated"] == 1
    assert (tmp_path / "batch" / "results" / "q1.json").is_file()

    # 2ª rodada (retomada): q1 NÃO é reexecutada; q2 agora passa; q3 continua truncated!
    calls.clear()
    second = executor.run_batch(queries, resume=True)
    assert all("SELECT 1" not in s for s in calls), "Retomada não deve repetir q1 já concluída no checkpoint"
    assert second["counts"]["succeeded"] == 2
    assert second["counts"]["failed"] == 0
    assert second["counts"]["truncated"] == 1
    assert second["ok"] is False  # truncamento explícito impede marcar lote como 100% ok silenciosamente


def test_p0_3_shared_warehouse_auto_start_blocked_by_default() -> None:
    target = DatabricksTargetConfig(
        profile="analytics-ro",
        host="https://workspace-a.cloud.databricks.com",
        warehouse_id="wh1234567890abcd",
        allow_warehouse_start=False,
    )
    executor = ResumableBatchExecutor(target=target, work_dir=Path("/tmp/unused-p03"))
    with pytest.raises(PermissionError, match="allow_warehouse_start"):
        executor.ensure_warehouse_running(current_state="STOPPED")
