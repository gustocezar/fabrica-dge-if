#!/usr/bin/env python3
"""CLI do Executor SQL Databricks Windows-safe (stdin/UTF-8) e retomável por checkpoint (P0.3)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from databricks_factory.powerbi.dbx_sql_executor import (
    BatchQuerySpec,
    DatabricksTargetConfig,
    ResumableBatchExecutor,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Execute Databricks SQL batch with UTF-8/stdin transport and resumable checkpoints.")
    parser.add_argument("--plan", required=True, help="JSON file with list of {query_id, sql, visual_ref?}")
    parser.add_argument("--work-dir", required=True, help="Directory for checkpoint.json and results/*.json")
    parser.add_argument("--profile", required=True, help="Explicit Databricks CLI profile")
    parser.add_argument("--host", required=True, help="Databricks workspace URL (https://...)")
    parser.add_argument("--expected-host", default="", help="Optional expected host to guard against profile mismatch")
    parser.add_argument("--warehouse-id", required=True, help="SQL Warehouse ID")
    parser.add_argument("--max-rows", type=int, default=50_000, help="Max rows before flagging truncated")
    parser.add_argument("--resume", action="store_true", help="Resume from existing checkpoint.json")
    args = parser.parse_args(argv)

    raw_plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    queries = [
        BatchQuerySpec(
            query_id=str(item["query_id"]),
            sql=str(item["sql"]),
            visual_ref=str(item.get("visual_ref") or ""),
        )
        for item in raw_plan
    ]
    target = DatabricksTargetConfig(
        profile=args.profile,
        host=args.host,
        expected_host=args.expected_host,
        warehouse_id=args.warehouse_id,
    )
    executor = ResumableBatchExecutor(target=target, work_dir=Path(args.work_dir), max_rows=args.max_rows)
    summary = executor.run_batch(queries, resume=args.resume)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
