"""Azure DevOps Work Item Linker & Sync Bridge for Delivery Graph (DGE-IF).

Connects `delivery-graph/graph.json` and `delivery-graph/sync/ado.json` with Azure Boards:
- Links DGE nodes to an existing Parent PBI / User Story / Feature ID (`--parent-id`)
- Persists manual or API-created Work Item IDs (`--link NODE-001=8421`) so `dge sync ado`
  switches from `create` to `update` without duplicating cards
- Supports optional live Azure DevOps REST API sync when `--apply` is passed together with
  `AZURE_DEVOPS_TOKEN` (env var only — never hardcoded)
"""

from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
import sys
from typing import Any
import urllib.request


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def link_ado_items(
    sync_path: Path,
    graph_path: Path,
    parent_id: str | None = None,
    links: dict[str, str] | None = None,
    org: str | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    sync_data = load_json(sync_path)
    graph = load_json(graph_path)
    nodes_map = sync_data.setdefault("nodes", {})

    if org:
        sync_data["organization"] = org
    if project:
        sync_data["project"] = project
    if parent_id:
        sync_data["parent_work_item_id"] = str(parent_id)

    # Ensure every graph node exists in sync_data.nodes
    for node in graph.get("nodes", []):
        nid = node["id"]
        entry = nodes_map.setdefault(
            nid,
            {
                "action": "create",
                "ado_task_id": f"dry-run:{nid}",
                "last_synced_status": node.get("status", "proposed"),
                "title": f"[{nid}] {node.get('title', '')}",
            },
        )
        if parent_id:
            entry["parent_work_item_id"] = str(parent_id)

    # Apply explicit NODE=ADO_ID links
    updated_links: list[str] = []
    for nid, ado_id in (links or {}).items():
        if nid not in nodes_map:
            nodes_map[nid] = {"title": nid}
        nodes_map[nid]["ado_task_id"] = str(ado_id)
        nodes_map[nid]["action"] = "update"
        if parent_id:
            nodes_map[nid]["parent_work_item_id"] = str(parent_id)
        updated_links.append(f"{nid} -> ADO#{ado_id}")

    # Mirror ado_task_id inside graph.json node.sync metadata (non-destructive)
    if graph.get("nodes") and (links or parent_id):
        for node in graph["nodes"]:
            nid = node["id"]
            if nid in nodes_map:
                node_sync = node.setdefault("sync", {})
                ado_id = nodes_map[nid].get("ado_task_id", "")
                if ado_id and not str(ado_id).startswith("dry-run:"):
                    node_sync["ado_task_id"] = str(ado_id)
                if parent_id:
                    node_sync["ado_parent_id"] = str(parent_id)
        save_json(graph_path, graph)

    save_json(sync_path, sync_data)
    return {
        "ok": True,
        "mode": "linked",
        "sync_file": str(sync_path),
        "parent_work_item_id": sync_data.get("parent_work_item_id"),
        "updated_links": updated_links,
        "total_nodes": len(nodes_map),
    }


def push_to_azure_devops(sync_path: Path) -> dict[str, Any]:
    """Optional live REST API push using AZURE_DEVOPS_TOKEN env var."""
    token = os.environ.get("AZURE_DEVOPS_TOKEN", "").strip()
    if not token:
        return {
            "ok": False,
            "error": "AZURE_DEVOPS_TOKEN não definido no ambiente. Use modo dry-run ou configure a variável de ambiente / WIF.",
        }

    sync_data = load_json(sync_path)
    org = sync_data.get("organization")
    project = sync_data.get("project")
    if not org or not project:
        return {"ok": False, "error": "organization e project devem estar definidos em delivery-graph/sync/ado.json"}

    auth = base64.b64encode(f":{token}".encode("utf-8")).decode("ascii")
    results: list[dict[str, Any]] = []
    parent_id = sync_data.get("parent_work_item_id")

    for nid, entry in sync_data.get("nodes", {}).items():
        ado_id = str(entry.get("ado_task_id", ""))
        is_update = bool(ado_id) and not ado_id.startswith("dry-run:")
        title = entry.get("title") or f"[{nid}] Task"

        patch_ops: list[dict[str, Any]] = [
            {"op": "add", "path": "/fields/System.Title", "value": title},
            {
                "op": "add",
                "path": "/fields/System.History",
                "value": f"Sincronizado pela Fábrica DGE-IF (node={nid}, status={entry.get('last_synced_status')}).",
            },
        ]
        if not is_update and parent_id:
            patch_ops.append(
                {
                    "op": "add",
                    "path": "/relations/-",
                    "value": {
                        "rel": "System.LinkTypes.Hierarchy-Reverse",
                        "url": f"https://dev.azure.com/{org}/{project}/_apis/wit/workItems/{parent_id}",
                    },
                }
            )

        if is_update:
            url = f"https://dev.azure.com/{org}/{project}/_apis/wit/workitems/{ado_id}?api-version=7.1"
            method = "PATCH"
        else:
            url = f"https://dev.azure.com/{org}/{project}/_apis/wit/workitems/$Task?api-version=7.1"
            method = "POST"

        req = urllib.request.Request(
            url,
            data=json.dumps(patch_ops).encode("utf-8"),
            method=method,
            headers={
                "Authorization": f"Basic {auth}",
                "Content-Type": "application/json-patch+json",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            created = json.loads(resp.read().decode("utf-8"))
        real_id = str(created.get("id", ado_id))
        entry["ado_task_id"] = real_id
        entry["action"] = "update"
        results.append({"node_id": nid, "ado_task_id": real_id, "operation": "updated" if is_update else "created"})

    save_json(sync_path, sync_data)
    return {"ok": True, "mode": "live-rest", "results": results}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Link or sync DGE nodes to Azure DevOps cards")
    parser.add_argument("--repo-root", default=".", help="Repository root")
    parser.add_argument("--parent-id", default="", help="Parent Azure Boards PBI/Story/Feature ID")
    parser.add_argument("--org", default="", help="Azure DevOps organization")
    parser.add_argument("--project", default="", help="Azure DevOps project")
    parser.add_argument(
        "--link",
        action="append",
        default=[],
        help="Link node to existing ADO Work Item ID (format: NODE-001=8421)",
    )
    parser.add_argument("--apply", action="store_true", help="Push live via Azure DevOps REST API (requires AZURE_DEVOPS_TOKEN)")
    args = parser.parse_args(argv)

    root = Path(args.repo_root).resolve()
    sync_path = root / "delivery-graph" / "sync" / "ado.json"
    graph_path = root / "delivery-graph" / "graph.json"

    links: dict[str, str] = {}
    for item in args.link:
        if "=" not in item:
            print(json.dumps({"ok": False, "error": f"Formato inválido em --link: {item} (use NODE-001=8421)"}))
            return 2
        nid, ado_id = item.split("=", 1)
        links[nid.strip()] = ado_id.strip()

    res = link_ado_items(
        sync_path=sync_path,
        graph_path=graph_path,
        parent_id=args.parent_id or None,
        links=links or None,
        org=args.org or None,
        project=args.project or None,
    )

    if args.apply:
        res = push_to_azure_devops(sync_path)

    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
