#!/usr/bin/env python3
"""Raw Intake Inventory & Delta Scanner (Zero-LLM FinOps Triage).

Mantém um inventário determinístico por SHA-256 de todos os arquivos brutos
(incluindo subpastas) em `docs/raw_notes/` para que `/intentwise` (ou Pass 0)
leia APENAS arquivos NEW ou MODIFIED — economizando tokens e evitando context rot.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SUPPORTED_EXTENSIONS = {
    ".md", ".txt", ".yaml", ".yml", ".json", ".csv", ".sql",
    ".pdf", ".docx", ".xlsx", ".tmdl", ".pbir", ".pbip",
}
IGNORED_NAMES = {".intake-inventory.json", ".intake-delta-brief.md", ".DS_Store", ".gitkeep"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def discover_raw_files(source_dir: Path) -> dict[str, dict]:
    found: dict[str, dict] = {}
    if not source_dir.exists():
        return found
    for p in sorted(source_dir.rglob("*")):
        if not p.is_file():
            continue
        if p.name in IGNORED_NAMES or any(part.startswith(".") for part in p.relative_to(source_dir).parts):
            continue
        if p.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        rel = p.relative_to(source_dir).as_posix()
        st = p.stat()
        folder = str(Path(rel).parent) if "/" in rel else "."
        found[rel] = {
            "relative_path": rel,
            "folder": folder,
            "extension": p.suffix.lower(),
            "size_bytes": st.st_size,
            "mtime": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
            "sha256": sha256_file(p),
        }
    return found


def load_inventory(inventory_path: Path) -> dict:
    if not inventory_path.exists():
        return {"schema_version": "1.0", "updated_at": None, "files": {}}
    try:
        data = json.loads(inventory_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("files"), dict):
            return data
    except Exception:
        pass
    return {"schema_version": "1.0", "updated_at": None, "files": {}}


def scan_intake(repo_root: Path, source_rel: str = "docs/raw_notes") -> dict:
    source_dir = (repo_root / source_rel).resolve()
    inventory_path = source_dir / ".intake-inventory.json"
    inv = load_inventory(inventory_path)
    recorded = inv.get("files", {})
    current = discover_raw_files(source_dir)

    new_files = []
    modified_files = []
    unchanged_files = []
    deleted_files = []

    for rel, meta in current.items():
        full_rel = f"{source_rel}/{rel}"
        entry = {**meta, "repo_path": full_rel}
        prev = recorded.get(rel)
        if not prev:
            entry["status"] = "NEW"
            new_files.append(entry)
        elif prev.get("sha256") != meta["sha256"]:
            entry["status"] = "MODIFIED"
            entry["previous_sha256"] = prev.get("sha256")
            entry["affected_contracts"] = prev.get("contracts", [])
            modified_files.append(entry)
        else:
            entry["status"] = "UNCHANGED"
            entry["contracts"] = prev.get("contracts", [])
            entry["processed_at"] = prev.get("processed_at")
            unchanged_files.append(entry)

    for rel, prev in sorted(recorded.items()):
        if rel not in current:
            deleted_files.append({
                "relative_path": rel,
                "repo_path": f"{source_rel}/{rel}",
                "status": "DELETED",
                "previous_sha256": prev.get("sha256"),
                "affected_contracts": prev.get("contracts", []),
            })

    skipped_bytes = sum(f["size_bytes"] for f in unchanged_files)
    delta_files = new_files + modified_files
    delta_paths = [f["repo_path"] for f in delta_files]

    if delta_paths:
        joined = ", ".join(delta_paths)
        prompt = (
            f"Use /intentwise para analisar SOMENTE os arquivos novos/alterados do inventário incremental "
            f"({joined}) e gerar/atualizar o contrato em .intentwise/drafts/ sem reler arquivos já processados."
        )
    else:
        prompt = "Nenhum arquivo novo ou alterado em docs/raw_notes/. Adicione ou edite um arquivo bruto antes de rodar /intentwise."

    return {
        "ok": True,
        "source_dir": source_rel,
        "inventory_file": f"{source_rel}/.intake-inventory.json",
        "counts": {
            "total_present": len(current),
            "new": len(new_files),
            "modified": len(modified_files),
            "unchanged": len(unchanged_files),
            "deleted": len(deleted_files),
            "delta_to_read": len(delta_files),
        },
        "finops": {
            "skipped_bytes": skipped_bytes,
            "estimated_tokens_saved": max(0, round(skipped_bytes / 4)),
        },
        "delta_files": delta_files,
        "unchanged_files": unchanged_files,
        "deleted_files": deleted_files,
        "intentwise_prompt": prompt,
    }


def mark_processed(
    repo_root: Path,
    contract_id: str,
    source_rel: str = "docs/raw_notes",
    only_paths: list[str] | None = None,
    prune_deleted: bool = False,
) -> dict:
    source_dir = (repo_root / source_rel).resolve()
    source_dir.mkdir(parents=True, exist_ok=True)
    inventory_path = source_dir / ".intake-inventory.json"
    inv = load_inventory(inventory_path)
    recorded = inv.get("files", {})
    current = discover_raw_files(source_dir)
    now = datetime.now(timezone.utc).isoformat()

    normalized_filter = None
    if only_paths:
        normalized_filter = {
            p.replace(f"{source_rel}/", "").lstrip("./") for p in only_paths
        }

    marked: list[str] = []
    for rel, meta in current.items():
        if normalized_filter is not None and rel not in normalized_filter:
            continue
        prev = recorded.get(rel, {})
        contracts = list(prev.get("contracts", []))
        if contract_id and contract_id not in contracts:
            contracts.append(contract_id)
        recorded[rel] = {
            "sha256": meta["sha256"],
            "size_bytes": meta["size_bytes"],
            "folder": meta["folder"],
            "contracts": contracts,
            "processed_at": now,
        }
        marked.append(f"{source_rel}/{rel}")

    pruned: list[str] = []
    if prune_deleted:
        for rel in list(recorded.keys()):
            if rel not in current:
                del recorded[rel]
                pruned.append(f"{source_rel}/{rel}")

    inv["schema_version"] = "1.0"
    inv["updated_at"] = now
    inv["files"] = dict(sorted(recorded.items()))
    inventory_path.write_text(json.dumps(inv, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return {
        "ok": True,
        "contract_id": contract_id,
        "marked_count": len(marked),
        "marked_files": marked,
        "pruned_deleted": pruned,
        "inventory_file": f"{source_rel}/.intake-inventory.json",
    }


def write_delta_brief(repo_root: Path, source_rel: str = "docs/raw_notes", output_rel: str | None = None) -> dict:
    result = scan_intake(repo_root, source_rel)
    out_path = repo_root / (output_rel or f"{source_rel}/.intake-delta-brief.md")
    lines = [
        "# Raw Intake Delta Brief (Gerado Deterministicamente — Zero LLM)",
        "",
        f"- **Pasta Monitorada:** `{source_rel}/`",
        f"- **Novos:** `{result['counts']['new']}` | **Alterados:** `{result['counts']['modified']}` | **Ignorados (já processados):** `{result['counts']['unchanged']}` | **Removidos:** `{result['counts']['deleted']}`",
        f"- **Economia FinOps estimada:** ~`{result['finops']['estimated_tokens_saved']}` tokens não relidos (`{result['finops']['skipped_bytes']}` bytes)",
        "",
        "## Arquivos para Ler Agora (`NEW` + `MODIFIED`)",
        "",
    ]
    if not result["delta_files"]:
        lines.append("_Nenhum arquivo novo ou alterado pendente de ingestão._")
    else:
        for f in result["delta_files"]:
            extra = ""
            if f["status"] == "MODIFIED" and f.get("affected_contracts"):
                extra = f" — ⚠️ Contratos anteriores impactados: `{', '.join(f['affected_contracts'])}`"
            lines.append(f"- **[{f['status']}]** `{f['repo_path']}` (pasta `{f['folder']}`, `{f['size_bytes']}B`){extra}")
    if result["deleted_files"]:
        lines.extend(["", "## Arquivos Removidos (`DELETED`)", ""])
        for f in result["deleted_files"]:
            lines.append(f"- **[DELETED]** `{f['repo_path']}` — contratos que referenciavam: `{', '.join(f.get('affected_contracts', [])) or 'nenhum'}`")
    lines.extend(["", "## Prompt Recomendado para `/intentwise`", "", "```text", result["intentwise_prompt"], "```", ""])
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return {**result, "delta_brief_path": out_path.relative_to(repo_root).as_posix()}


def main() -> int:
    parser = argparse.ArgumentParser(description="Raw Intake Inventory & Delta Scanner")
    parser.add_argument("command", choices=["scan", "mark-processed", "delta-brief"], default="scan", nargs="?")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--source-dir", default="docs/raw_notes")
    parser.add_argument("--contract", default="IW-001", help="ID do contrato/pass que consumiu os arquivos")
    parser.add_argument("--paths", nargs="*", help="Lista opcional de caminhos específicos a marcar")
    parser.add_argument("--prune-deleted", action="store_true")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve()
    if args.command == "scan":
        out = scan_intake(repo_root, args.source_dir)
    elif args.command == "delta-brief":
        out = write_delta_brief(repo_root, args.source_dir, args.output)
    else:
        out = mark_processed(repo_root, args.contract, args.source_dir, args.paths, args.prune_deleted)

    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
