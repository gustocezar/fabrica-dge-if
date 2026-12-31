"""P0.1 — Proveniência por hash SHA-256 em streaming, inspeção seletiva e inventário exato de relacionamentos."""

from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PBIX_MEMORY_WARNING_BYTES = 2 * 1024 * 1024 * 1024  # 2 GiB
HASH_CHUNK_BYTES = 1024 * 1024  # 1 MiB streaming chunks


def compute_file_sha256(path: Path) -> str:
    """Calcula SHA-256 em streaming (1 MiB por chunk) — seguro para PBIX > 2 GB."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def _decode_utf16(raw: bytes) -> str:
    has_bom = raw.startswith(b"\xff\xfe")
    return raw.decode("utf-16" if has_bom else "utf-16-le")


def summarize_relationships(relationships: list[dict[str, Any]]) -> dict[str, Any]:
    """Sumariza exclusivamente os relacionamentos declarados no modelo, sem jamais inferir ou criar novos."""
    items: list[dict[str, Any]] = []
    active_count = 0
    inactive_count = 0
    both_directions_count = 0
    many_to_many_count = 0

    for rel in relationships:
        is_active = rel.get("isActive", True) is not False
        cross = str(rel.get("crossFilteringBehavior") or "oneDirection")
        from_card = str(rel.get("fromCardinality") or "many").lower()
        to_card = str(rel.get("toCardinality") or "one").lower()
        is_m2m = from_card == "many" and to_card == "many"

        if is_active:
            active_count += 1
        else:
            inactive_count += 1
        if cross.lower() == "bothdirections":
            both_directions_count += 1
        if is_m2m:
            many_to_many_count += 1

        items.append(
            {
                "name": str(rel.get("name") or ""),
                "from_table": str(rel.get("fromTable") or ""),
                "from_column": str(rel.get("fromColumn") or ""),
                "to_table": str(rel.get("toTable") or ""),
                "to_column": str(rel.get("toColumn") or ""),
                "is_active": is_active,
                "cross_filtering": cross,
                "from_cardinality": from_card,
                "to_cardinality": to_card,
                "is_many_to_many": is_m2m,
            }
        )

    return {
        "total": len(items),
        "active": active_count,
        "inactive": inactive_count,
        "both_directions": both_directions_count,
        "many_to_many": many_to_many_count,
        "items": items,
    }


def inspect_archive_selectively(
    artifact_path: Path,
    *,
    memory_warning_bytes: int = PBIX_MEMORY_WARNING_BYTES,
) -> dict[str, Any]:
    """Inspeciona entradas do ZIP (.pbit/.pbix/.pbip.zip) sem carregar o binário DataModel na RAM."""
    stat = artifact_path.stat()
    entries: list[dict[str, Any]] = []
    datamodel_uncompressed_bytes = 0
    has_datamodel_schema = False
    has_datamodel_binary = False
    has_legacy_layout = False
    has_pbir_layout = False
    has_datamashup = False

    with zipfile.ZipFile(artifact_path, "r") as zf:
        for info in zf.infolist():
            name = info.filename
            entries.append({"name": name, "file_size": info.file_size, "compress_size": info.compress_size})
            if name == "DataModelSchema":
                has_datamodel_schema = True
            elif name == "DataModel":
                has_datamodel_binary = True
                datamodel_uncompressed_bytes = info.file_size
            elif name == "Report/Layout":
                has_legacy_layout = True
            elif name.startswith("Report/definition/pages/") and name.endswith("/page.json"):
                has_pbir_layout = True
            elif name == "DataMashup":
                has_datamashup = True

    exceeds_warning = stat.st_size >= memory_warning_bytes or datamodel_uncompressed_bytes >= memory_warning_bytes
    return {
        "artifact_name": artifact_path.name,
        "artifact_type": artifact_path.suffix.lower(),
        "file_size_bytes": stat.st_size,
        "entries_count": len(entries),
        "has_datamodel_schema": has_datamodel_schema,
        "has_datamodel_binary": has_datamodel_binary,
        "datamodel_uncompressed_bytes": datamodel_uncompressed_bytes,
        "has_legacy_layout": has_legacy_layout,
        "has_pbir_layout": has_pbir_layout,
        "has_datamashup": has_datamashup,
        "exceeds_pbix_memory_warning": exceeds_warning,
        "memory_warning": (
            f"Artefato excede {memory_warning_bytes // (1024**3)} GiB; use extração seletiva (layout/M/contexto) ou exporte .pbit."
            if exceeds_warning
            else None
        ),
    }


def _extract_model_inventory_from_pbit(artifact_path: Path) -> dict[str, Any]:
    with zipfile.ZipFile(artifact_path, "r") as zf:
        if "DataModelSchema" not in zf.namelist():
            return {
                "tables_count": 0,
                "table_names": [],
                "measures_count": 0,
                "relationships": summarize_relationships([]),
                "inventory_source": "archive_without_datamodelschema",
            }
        schema = json.loads(_decode_utf16(zf.read("DataModelSchema")))
        model = schema.get("model", {})
        tables = [
            t
            for t in model.get("tables", [])
            if not str(t.get("name", "")).startswith(("LocalDateTable_", "DateTableTemplate_"))
        ]
        measures_count = sum(len(t.get("measures", [])) for t in tables)
        return {
            "tables_count": len(tables),
            "table_names": sorted(str(t.get("name", "")) for t in tables),
            "measures_count": measures_count,
            "relationships": summarize_relationships(list(model.get("relationships", []))),
            "inventory_source": "DataModelSchema",
        }


def build_source_manifest(
    artifact_path: Path,
    *,
    tables: list[dict[str, Any]] | None = None,
    relationships: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Constrói manifesto de proveniência verificável (SHA-256 + inventário exato de modelo/relações)."""
    path = Path(artifact_path)
    stat = path.stat()
    archive_info = inspect_archive_selectively(path) if zipfile.is_zipfile(path) else {}

    if tables is not None and relationships is not None:
        inventory = {
            "tables_count": len(tables),
            "table_names": sorted(str(t.get("name", "")) for t in tables),
            "measures_count": sum(len(t.get("measures", [])) for t in tables),
            "relationships": summarize_relationships(relationships),
            "inventory_source": "extracted_ir",
        }
    elif zipfile.is_zipfile(path):
        inventory = _extract_model_inventory_from_pbit(path)
    else:
        inventory = {
            "tables_count": 0,
            "table_names": [],
            "measures_count": 0,
            "relationships": summarize_relationships([]),
            "inventory_source": "non_archive",
        }

    return {
        "schema_version": "1.0",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "artifact_name": path.name,
        "artifact_type": path.suffix.lower(),
        "file_size_bytes": stat.st_size,
        "modified_at_utc": datetime.fromtimestamp(stat.st_mtime, tz=UTC).isoformat(),
        "sha256": compute_file_sha256(path),
        "archive_info": archive_info,
        "model_inventory": inventory,
    }


def verify_source_compatibility(expected_manifest: dict[str, Any], candidate_manifest: dict[str, Any]) -> dict[str, Any]:
    """Bloqueia mistura de fontes/revisões diferentes quando SHA-256 ou inventário de modelo divergem."""
    diffs: list[str] = []

    if expected_manifest.get("sha256") != candidate_manifest.get("sha256"):
        diffs.append(
            f"sha256 diverge: esperado {str(expected_manifest.get('sha256', ''))[:12]}... "
            f"vs candidato {str(candidate_manifest.get('sha256', ''))[:12]}..."
        )

    exp_inv = expected_manifest.get("model_inventory") or {}
    cand_inv = candidate_manifest.get("model_inventory") or {}

    if exp_inv.get("tables_count") != cand_inv.get("tables_count"):
        diffs.append(
            f"tables_count diverge: {exp_inv.get('tables_count')} vs {cand_inv.get('tables_count')}"
        )

    exp_tables = set(exp_inv.get("table_names") or [])
    cand_tables = set(cand_inv.get("table_names") or [])
    if exp_tables != cand_tables:
        added = sorted(cand_tables - exp_tables)
        removed = sorted(exp_tables - cand_tables)
        diffs.append(f"tabelas diferem: adicionadas={added}, removidas={removed}")

    exp_rel = (exp_inv.get("relationships") or {}).get("total")
    cand_rel = (cand_inv.get("relationships") or {}).get("total")
    if exp_rel != cand_rel:
        diffs.append(f"relationships.total diverge: {exp_rel} vs {cand_rel}")

    if diffs:
        return {
            "ok": False,
            "error_code": "SOURCE_MISMATCH",
            "message": "Fontes/revisões de Power BI incompatíveis; recuse reutilizar plano ou dados entre revisões diferentes.",
            "differences": diffs,
        }
    return {
        "ok": True,
        "error_code": None,
        "message": "Proveniência compatível (SHA-256 e inventário idênticos).",
        "differences": [],
    }
