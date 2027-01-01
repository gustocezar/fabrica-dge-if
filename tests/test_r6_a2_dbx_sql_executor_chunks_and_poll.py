"""TDD tests for Rodada 6 A2: ResumableBatchExecutor chunk pagination, row-count integrity, and async polling."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from databricks_factory.powerbi.dbx_sql_executor import (
    BatchQuerySpec,
    DatabricksTargetConfig,
    ResumableBatchExecutor,
)


def _target(timeout_sec: int = 120) -> DatabricksTargetConfig:
    return DatabricksTargetConfig(
        profile="analytics-ro",
        host="https://workspace-a.cloud.databricks.com",
        warehouse_id="wh1234567890abcd",
        query_timeout_sec=timeout_sec,
    )


def test_r6_a2_fetches_all_chunks_via_next_chunk_index(tmp_path: Path) -> None:
    """Statement with total_row_count=1000 across 3 chunks (400+400+200) must collect all 1000 rows."""
    calls: list[list[str]] = []

    def fake_runner(cmd: list[str], *, input_text: str, timeout: int) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        if "/api/2.0/sql/statements" in cmd and "post" in cmd:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps({
                    "statement_id": "stmt-chunks-1",
                    "status": {"state": "SUCCEEDED"},
                    "manifest": {
                        "truncated": False,
                        "total_row_count": 1000,
                        "total_chunk_count": 3,
                        "schema": {"columns": [{"name": "id"}]},
                    },
                    "result": {
                        "chunk_index": 0,
                        "next_chunk_index": 1,
                        "data_array": [[i] for i in range(400)],
                    },
                }),
                stderr="",
            )
        if "/api/2.0/sql/statements/stmt-chunks-1/result/chunks/1" in cmd:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps({
                    "chunk_index": 1,
                    "next_chunk_index": 2,
                    "data_array": [[i] for i in range(400, 800)],
                }),
                stderr="",
            )
        if "/api/2.0/sql/statements/stmt-chunks-1/result/chunks/2" in cmd:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps({
                    "chunk_index": 2,
                    "data_array": [[i] for i in range(800, 1000)],
                }),
                stderr="",
            )
        raise AssertionError(f"Unexpected command: {cmd}")

    executor = ResumableBatchExecutor(target=_target(), work_dir=tmp_path / "run_chunks", runner=fake_runner)
    summary = executor.run_batch([BatchQuerySpec(query_id="q_chunks", sql="SELECT id FROM t")])

    assert summary["ok"] is True
    assert summary["counts"]["succeeded"] == 1
    saved = json.loads((tmp_path / "run_chunks" / "results" / "q_chunks.json").read_text(encoding="utf-8"))
    assert saved["rows_returned"] == 1000
    assert saved["total_row_count"] == 1000
    assert len(saved["rows"]) == 1000
    assert saved["rows"][0] == [0]
    assert saved["rows"][-1] == [999]
    assert len(calls) == 3


def test_r6_a2_fails_when_rows_returned_differs_from_total_row_count(tmp_path: Path) -> None:
    """If API reports total_row_count=1000 but only returns 400 rows without further chunks, MUST fail (not succeeded!)."""

    def fake_runner(cmd: list[str], *, input_text: str, timeout: int) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout=json.dumps({
                "statement_id": "stmt-incomplete",
                "status": {"state": "SUCCEEDED"},
                "manifest": {
                    "truncated": False,
                    "total_row_count": 1000,
                    "total_chunk_count": 1,
                    "schema": {"columns": [{"name": "id"}]},
                },
                "result": {
                    "chunk_index": 0,
                    "data_array": [[i] for i in range(400)],
                },
            }),
            stderr="",
        )

    executor = ResumableBatchExecutor(target=_target(), work_dir=tmp_path / "run_incomplete", runner=fake_runner)
    summary = executor.run_batch([BatchQuerySpec(query_id="q_inc", sql="SELECT id FROM t")])

    assert summary["ok"] is False
    assert summary["counts"]["succeeded"] == 0
    assert summary["counts"]["failed"] == 1
    qinfo = summary["queries"]["q_inc"]
    assert qinfo["status"] == "failed"
    assert qinfo["error_category"] == "incomplete_result"
    assert not (tmp_path / "run_incomplete" / "results" / "q_inc.json").exists()


def test_r6_a2_polls_pending_and_running_until_succeeded(tmp_path: Path) -> None:
    """Queries returning PENDING -> RUNNING -> SUCCEEDED must be polled by statement_id until completion."""
    poll_states = ["RUNNING", "SUCCEEDED"]
    poll_idx = {"i": 0}
    seen_urls: list[str] = []

    def fake_runner(cmd: list[str], *, input_text: str, timeout: int) -> subprocess.CompletedProcess[str]:
        seen_urls.append(" ".join(cmd))
        if "post" in cmd and "/api/2.0/sql/statements" in cmd:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps({
                    "statement_id": "stmt-async-42",
                    "status": {"state": "PENDING"},
                }),
                stderr="",
            )
        if "get" in cmd and "/api/2.0/sql/statements/stmt-async-42" in cmd:
            st = poll_states[poll_idx["i"]]
            poll_idx["i"] += 1
            if st == "RUNNING":
                return subprocess.CompletedProcess(
                    cmd,
                    0,
                    stdout=json.dumps({"statement_id": "stmt-async-42", "status": {"state": "RUNNING"}}),
                    stderr="",
                )
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps({
                    "statement_id": "stmt-async-42",
                    "status": {"state": "SUCCEEDED"},
                    "manifest": {
                        "truncated": False,
                        "total_row_count": 2,
                        "schema": {"columns": [{"name": "v"}]},
                    },
                    "result": {"data_array": [[10], [20]]},
                }),
                stderr="",
            )
        raise AssertionError(f"Unexpected command: {cmd}")

    executor = ResumableBatchExecutor(
        target=_target(),
        work_dir=tmp_path / "run_poll",
        runner=fake_runner,
        sleep_fn=lambda _s: None,
    )
    summary = executor.run_batch([BatchQuerySpec(query_id="q_async", sql="SELECT v FROM slow_view")])

    assert summary["ok"] is True
    assert summary["counts"]["succeeded"] == 1
    assert any("/api/2.0/sql/statements/stmt-async-42" in u for u in seen_urls)
    saved = json.loads((tmp_path / "run_poll" / "results" / "q_async.json").read_text(encoding="utf-8"))
    assert saved["rows"] == [[10], [20]]


def test_r6_a2_cancels_running_statement_when_polling_exceeds_timeout(tmp_path: Path) -> None:
    """If polling exceeds query_timeout_sec, executor must cancel the statement_id and mark timeout failure."""
    clock = {"now": 0.0}
    cancel_called = {"flag": False}

    def fake_monotonic() -> float:
        return clock["now"]

    def fake_sleep(sec: float) -> None:
        clock["now"] += max(sec, 5.0)

    def fake_runner(cmd: list[str], *, input_text: str, timeout: int) -> subprocess.CompletedProcess[str]:
        if "post" in cmd and "/api/2.0/sql/statements/stmt-stuck-99/cancel" in cmd:
            cancel_called["flag"] = True
            return subprocess.CompletedProcess(cmd, 0, stdout="{}", stderr="")
        if "post" in cmd and "/api/2.0/sql/statements" in cmd:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps({"statement_id": "stmt-stuck-99", "status": {"state": "RUNNING"}}),
                stderr="",
            )
        if "get" in cmd and "/api/2.0/sql/statements/stmt-stuck-99" in cmd:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps({"statement_id": "stmt-stuck-99", "status": {"state": "RUNNING"}}),
                stderr="",
            )
        raise AssertionError(f"Unexpected command: {cmd}")

    executor = ResumableBatchExecutor(
        target=_target(timeout_sec=15),
        work_dir=tmp_path / "run_cancel",
        runner=fake_runner,
        sleep_fn=fake_sleep,
        monotonic_fn=fake_monotonic,
    )
    summary = executor.run_batch([BatchQuerySpec(query_id="q_stuck", sql="SELECT 1")])

    assert summary["ok"] is False
    assert summary["counts"]["failed"] == 1
    assert cancel_called["flag"] is True
    qinfo = summary["queries"]["q_stuck"]
    assert qinfo["status"] == "failed"
    assert qinfo["error_category"] == "timeout"
    assert qinfo["canceled"] is True
