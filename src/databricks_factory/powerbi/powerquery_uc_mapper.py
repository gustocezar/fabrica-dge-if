"""Assisted Power Query (M) -> Unity Catalog source mapper (v6.1.0).

Inspects Power Query M expressions extracted from `.pbit`/`.pbix` `DataMashup`
archives and produces structured Unity Catalog source suggestions.

Anti-hallucination rule: every suggestion is emitted with
`status = "suggested_awaiting_confirmation"` and NEVER auto-marked `confirmed`
without explicit human sign-off.
"""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from typing import Any

_DATABRICKS_CATALOGS_RE = re.compile(
    r'Databricks\.Catalogs\s*\(\s*"([^"]+)"(?:\s*,\s*"([^"]*)")?',
    re.IGNORECASE,
)
_DATABRICKS_NAV_RE = re.compile(
    r'\{\s*\[[^\]]*Name\s*=\s*"([^"]+)"[^\]]*Kind\s*=\s*"(Database|Schema|Table|View)"[^\]]*\]\s*\}',
    re.IGNORECASE,
)
_SQL_DB_RE = re.compile(
    r'Sql\.Database\s*\(\s*"([^"]+)"\s*,\s*"([^"]+)"',
    re.IGNORECASE,
)
_SQL_ITEM_RE = re.compile(
    r'\{\s*\[[^\]]*Schema\s*=\s*"([^"]+)"[^\]]*Item\s*=\s*"([^"]+)"[^\]]*\]\s*\}',
    re.IGNORECASE,
)
_NATIVE_QUERY_FROM_RE = re.compile(
    r"\bFROM\s+`?([A-Za-z0-9_]+)`?\.`?([A-Za-z0-9_]+)`?\.`?([A-Za-z0-9_]+)`?",
    re.IGNORECASE,
)
_SHARED_QUERY_RE = re.compile(
    r"shared\s+(?:#\"([^\"]+)\"|([A-Za-z0-9_]+))\s*=\s*(.*?);",
    re.DOTALL,
)


def extract_m_queries_from_archive(pbi_path: str | Path) -> list[dict[str, str]]:
    """Extract `shared <Name> = <expr>;` queries from embedded `DataMashup` inside `.pbit`/`.pbix`."""
    queries: list[dict[str, str]] = []
    p = Path(pbi_path)
    if not p.is_file():
        return queries
    with zipfile.ZipFile(p, "r") as zf:
        if "DataMashup" not in zf.namelist():
            return queries
        raw = zf.read("DataMashup")
    pk_idx = raw.find(b"PK\x03\x04")
    if pk_idx < 0:
        return queries
    try:
        with zipfile.ZipFile(io.BytesIO(raw[pk_idx:]), "r") as mzf:
            for member in mzf.namelist():
                if not member.lower().endswith(".m"):
                    continue
                txt = mzf.read(member).decode("utf-8-sig", errors="replace")
                for m in _SHARED_QUERY_RE.finditer(txt):
                    qname = (m.group(1) or m.group(2) or "").strip()
                    qexpr = (m.group(3) or "").strip()
                    if qname and qexpr:
                        queries.append({"name": qname, "expression": qexpr})
    except zipfile.BadZipFile:
        return []
    return queries


def _classify_single_m_query(table_name: str, expression: str) -> dict[str, Any]:
    expr = str(expression or "").strip()
    lower = expr.lower()

    dbx_match = _DATABRICKS_CATALOGS_RE.search(expr)
    if dbx_match:
        host = dbx_match.group(1).strip()
        http_path = (dbx_match.group(2) or "").strip()
        catalog = ""
        schema = ""
        table = ""
        for nav_name, nav_kind in _DATABRICKS_NAV_RE.findall(expr):
            k = nav_kind.lower()
            if k == "database" and not catalog:
                catalog = nav_name.strip()
            elif k == "schema" and not schema:
                schema = nav_name.strip()
            elif k in ("table", "view") and not table:
                table = nav_name.strip()
        if not (catalog and schema and table):
            nq = _NATIVE_QUERY_FROM_RE.search(expr)
            if nq:
                catalog, schema, table = nq.group(1), nq.group(2), nq.group(3)
        uc_fqn = f"{catalog}.{schema}.{table}" if (catalog and schema and table) else ""
        confidence = "high" if uc_fqn else "medium"
        return {
            "table_name": table_name,
            "source_kind": "databricks_uc",
            "is_unity_catalog_candidate": True,
            "host": host,
            "http_path": http_path,
            "catalog": catalog or None,
            "schema": schema or None,
            "table": table or None,
            "uc_fqn": uc_fqn or None,
            "confidence": confidence,
            "status": "suggested_awaiting_confirmation",
            "notes": (
                "Origem Databricks Unity Catalog detectada no Power Query (M); "
                "confirme workspace, catálogo e permissões antes de executar SQL."
            ),
        }

    sql_match = _SQL_DB_RE.search(expr)
    if sql_match:
        server = sql_match.group(1).strip()
        database = sql_match.group(2).strip()
        item_match = _SQL_ITEM_RE.search(expr)
        schema = item_match.group(1).strip() if item_match else ""
        table = item_match.group(2).strip() if item_match else ""
        return {
            "table_name": table_name,
            "source_kind": "sql_database",
            "is_unity_catalog_candidate": True,
            "host": server,
            "http_path": None,
            "catalog": database,
            "schema": schema or None,
            "table": table or None,
            "uc_fqn": None,
            "confidence": "medium" if (schema and table) else "low",
            "status": "suggested_awaiting_confirmation",
            "notes": (
                "Origem Sql.Database detectada no M; confirme se existe tabela equivalente "
                "ingerida no Unity Catalog (Lakehouse Federation / Lakeflow Connect)."
            ),
        }

    if any(tok in lower for tok in ("excel.workbook", "csv.document", "sharepoint.files", "file.contents", "web.contents")):
        return {
            "table_name": table_name,
            "source_kind": "external_file",
            "is_unity_catalog_candidate": False,
            "host": None,
            "http_path": None,
            "catalog": None,
            "schema": None,
            "table": None,
            "uc_fqn": None,
            "confidence": "high",
            "status": "suggested_awaiting_confirmation",
            "notes": (
                "Fonte externa (Excel/CSV/SharePoint/Web) fora do Databricks; "
                "avalie ingestão governada para Unity Catalog Volume antes da migração."
            ),
        }

    if any(tok in lower for tok in ("table.fromrows", "table.fromrecords", "#table(")):
        return {
            "table_name": table_name,
            "source_kind": "inline_static",
            "is_unity_catalog_candidate": False,
            "host": None,
            "http_path": None,
            "catalog": None,
            "schema": None,
            "table": None,
            "uc_fqn": None,
            "confidence": "high",
            "status": "suggested_awaiting_confirmation",
            "notes": "Tabela estática/digitada diretamente no Power BI (sem tabela física no Databricks).",
        }

    return {
        "table_name": table_name,
        "source_kind": "unknown",
        "is_unity_catalog_candidate": False,
        "host": None,
        "http_path": None,
        "catalog": None,
        "schema": None,
        "table": None,
        "uc_fqn": None,
        "confidence": "low",
        "status": "suggested_awaiting_confirmation",
        "notes": "Origem Power Query (M) dinâmica ou não reconhecida; revisão manual obrigatória.",
    }


def extract_uc_suggestions_from_m_queries(m_queries: list[dict[str, str]]) -> dict[str, Any]:
    """Generate structured, confirmation-gated Unity Catalog mapping suggestions from M queries."""
    suggestions = [
        _classify_single_m_query(str(q.get("name") or ""), str(q.get("expression") or ""))
        for q in m_queries
        if str(q.get("name") or "").strip()
    ]
    return {
        "ok": True,
        "requires_human_confirmation": True,
        "total_queries_analyzed": len(suggestions),
        "databricks_uc_candidates": sum(1 for s in suggestions if s["source_kind"] == "databricks_uc"),
        "external_or_static_count": sum(
            1 for s in suggestions if s["source_kind"] in ("external_file", "inline_static")
        ),
        "suggestions": suggestions,
    }


def suggest_uc_mappings_from_archive(pbi_path: str | Path) -> dict[str, Any]:
    """Extract M queries from `.pbit`/`.pbix` and return Unity Catalog mapping suggestions."""
    queries = extract_m_queries_from_archive(pbi_path)
    return extract_uc_suggestions_from_m_queries(queries)
