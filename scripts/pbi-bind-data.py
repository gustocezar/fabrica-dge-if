#!/usr/bin/env python3
"""CLI para vincular dados.json ou saída do dbx-sql-executor.py aos modelos HTML (4 temas) e React TSX (v6.1.0)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from databricks_factory.powerbi.data_binder import bind_consulted_data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bind validated Databricks query results (dados.json or checkpoint dir) into HTML (4 themes) & React TS."
    )
    parser.add_argument("--input", required=True, help="Path to dados.json or dbx-sql-executor work-dir")
    parser.add_argument("--out-dir", required=True, help="Output directory for bound_dashboard.html & BoundDashboardData.ts")
    parser.add_argument("--title", default="Power BI Migration Dashboard", help="Dashboard title")
    args = parser.parse_args(argv)

    report = bind_consulted_data(args.input, args.out_dir, title=args.title)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
