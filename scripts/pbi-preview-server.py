#!/usr/bin/env python3
"""CLI for UTF-8 anti-mojibake check, hash-traceable revision index, and 127.0.0.1 HTTP preview (P2.4)."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from databricks_factory.powerbi.preview_server import (
    RevisionEntry,
    build_revision_index_html,
    start_local_preview_server,
    validate_utf8_no_mojibake,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="UTF-8 Preview Server & Anti-Mojibake Validator (127.0.0.1 only)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_chk = sub.add_parser("check-utf8", help="Validate UTF-8 encoding and detect CP1252 mojibake")
    p_chk.add_argument("target", help="File or directory to inspect")

    p_idx = sub.add_parser("build-index", help="Build UTF-8 revision index HTML from manifest JSON")
    p_idx.add_argument("--manifest-json", required=True)
    p_idx.add_argument("--out-dir", required=True)

    p_srv = sub.add_parser("serve", help="Start loopback 127.0.0.1 UTF-8 preview server")
    p_srv.add_argument("--dir", required=True)
    p_srv.add_argument("--port", type=int, default=8088)

    args = parser.parse_args()
    if args.cmd == "check-utf8":
        res = validate_utf8_no_mojibake(args.target)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["ok"] else 1

    if args.cmd == "build-index":
        raw = json.loads(Path(args.manifest_json).read_text(encoding="utf-8"))
        entries = [RevisionEntry(**item) for item in raw]
        idx_path = build_revision_index_html(entries, args.out_dir)
        print(json.dumps({"ok": True, "index_path": str(idx_path)}, indent=2, ensure_ascii=False))
        return 0

    server, url = start_local_preview_server(args.dir, host="127.0.0.1", port=args.port)
    print(json.dumps({"ok": True, "url": url}, indent=2, ensure_ascii=False), flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
