#!/usr/bin/env python3
"""Motor da Camada de Ontologia & Prontidão Databricks Genie (Ontology + W3C JSON-LD + NL->SQL).

Conecta a Ontologia de Negócio (`ontology/orders_ontology.yaml`) com:
- Unity Catalog Metric View YAML 1.1 (`orders_executive.metric_view.sql`)
- Power BI PBIR 2.15 (`bi/orders_executive_rebuilt/`)
- Catálogo de Governança (`docs/DATA-GOVERNANCE-CATALOG.json`)

Comandos:
- `validate`: calcula o Genie & Ontology Readiness Score (0–100) com critérios rígidos.
- `export`: gera `ontology/orders_ontology.jsonld`, `ontology/genie_space_bundle.json`
  e `docs/ONTOLOGY-AND-GENIE-READINESS.md`.
- `resolve --query "..."`: resolve uma pergunta de negócio em PT-BR/EN usando sinônimos da ontologia
  diretamente para uma query SQL `MEASURE()` governada (sem alucinação).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any
import yaml

SCRIPTS_DIR = Path(__file__).resolve().parent


def _norm(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_ontology(repo_root: Path) -> dict[str, Any]:
    return yaml.safe_load((repo_root / "ontology" / "orders_ontology.yaml").read_text(encoding="utf-8"))


def validate_ontology_readiness(repo_root: Path) -> dict[str, Any]:
    ont = _load_ontology(repo_root)
    e2e = _load_mod(SCRIPTS_DIR / "bi-e2e-reconciliation.py", "bi_e2e_reconciliation")
    reg = _load_mod(SCRIPTS_DIR / "pbi-regression.py", "pbi_regression")

    _, mv = e2e._parse_uc_metric_view(repo_root / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql")
    uc_measure_names = {m["name"] for m in mv.get("measures", [])}
    pbi_measure_names = set(reg._parse_tmdl_measures(repo_root / "bi" / "orders_executive_rebuilt").keys())

    entities = ont.get("entities", [])
    entity_ids = {e["id"] for e in entities}
    relationships = ont.get("relationships", [])
    glossary = ont.get("business_glossary", [])
    glossary_metrics = {g["metric"] for g in glossary}
    certified_qs = ont.get("genie_certified_questions", [])

    findings: list[str] = []
    checks: dict[str, dict[str, Any]] = {}

    # Check 1 (20 pts): Entidades completas (uc_table, grain, primary_key, pii_classification, synonyms)
    ent_ok = len(entities) >= 4 and all(
        e.get("uc_table") and e.get("grain") and e.get("primary_key") and e.get("pii_classification") and e.get("synonyms")
        for e in entities
    )
    checks["entities_governed"] = {"passed": ent_ok, "weight": 20, "count": len(entities)}
    if not ent_ok:
        findings.append("Entidades incompletas na ontologia (exigido uc_table, grain, primary_key, pii_classification e synonyms).")

    # Check 2 (20 pts): Relacionamentos válidos com cardinalidade e entidades existentes
    rel_ok = len(relationships) >= 3 and all(
        r.get("from_entity") in entity_ids and r.get("to_entity") in entity_ids and r.get("cardinality") and r.get("join_on")
        for r in relationships
    )
    checks["relationships_typed"] = {"passed": rel_ok, "weight": 20, "count": len(relationships)}
    if not rel_ok:
        findings.append("Relacionamentos inválidos ou sem cardinalidade/entidades registradas.")

    # Check 3 (25 pts): Cobertura 100% do Glossário de Negócio ↔ UC Metric View (9/9) ↔ Power BI (9/9)
    missing_uc = sorted(uc_measure_names - glossary_metrics)
    missing_pbi = sorted(pbi_measure_names - glossary_metrics)
    syn_ok = all(len(g.get("synonyms") or []) >= 2 and g.get("owner") and g.get("definition") for g in glossary)
    cov_ok = (not missing_uc) and (not missing_pbi) and syn_ok
    checks["glossary_100pct_metric_coverage"] = {
        "passed": cov_ok,
        "weight": 25,
        "glossary_count": len(glossary),
        "uc_measures_count": len(uc_measure_names),
        "pbi_measures_count": len(pbi_measure_names),
        "missing_uc": missing_uc,
        "missing_pbi": missing_pbi,
    }
    if not cov_ok:
        findings.append(f"Cobertura incompleta de glossário/sinônimos: missing_uc={missing_uc}, missing_pbi={missing_pbi}")

    # Check 4 (15 pts): Classificação PII/LGPD explícita em entidades restritas
    pii_ok = any("sha256" in str(e.get("pii_classification", "")).lower() or "lgpd" in str(e.get("pii_classification", "")).lower() for e in entities)
    checks["pii_lgpd_classification"] = {"passed": pii_ok, "weight": 15}
    if not pii_ok:
        findings.append("Ontologia sem classificação PII/LGPD explícita.")

    # Check 5 (20 pts): Perguntas Certificadas para Databricks Genie usando MEASURE()
    genie_ok = len(certified_qs) >= 3 and all("MEASURE(" in q.get("sql", "") and ont.get("metric_view_source", "") in q.get("sql", "") for q in certified_qs)
    checks["genie_certified_questions"] = {"passed": genie_ok, "weight": 20, "count": len(certified_qs)}
    if not genie_ok:
        findings.append("Perguntas certificadas para Databricks Genie ausentes ou sem MEASURE() sobre a Metric View.")

    score = sum(c["weight"] for c in checks.values() if c["passed"])
    grade = "A+ (Production Ready)" if score >= 95 else ("B (Needs Tuning)" if score >= 75 else "C (Incomplete)")

    # Check 6 (obrigatório para ok=True): artefatos exportados em disco devem estar 100% sincronizados com export
    expected_files = _build_expected_exports(ont, score, grade)
    drifted_files: list[str] = []
    for rel_path, expected_content in expected_files.items():
        disk_path = repo_root / rel_path
        if not disk_path.exists() or disk_path.read_text(encoding="utf-8") != expected_content:
            drifted_files.append(rel_path)

    sync_ok = len(drifted_files) == 0
    checks["exported_artifacts_in_sync"] = {
        "passed": sync_ok,
        "weight": 0,
        "drifted_files": drifted_files,
    }
    if not sync_ok:
        score = max(0, score - 20)
        grade = "B (Needs Tuning)" if score >= 75 else "C (Incomplete)"
        findings.append(
            f"Artefatos exportados da ontologia/Genie estão desatualizados ({', '.join(drifted_files)}). "
            "Execute `python3 scripts/ontology-engine.py export --repo-root .`."
        )

    return {
        "ok": score == 100 and len(findings) == 0 and sync_ok,
        "ontology_version": ont.get("ontology_version"),
        "domain": ont.get("domain"),
        "metric_view_source": ont.get("metric_view_source"),
        "genie_readiness_score": score,
        "readiness_grade": grade,
        "checks": checks,
        "findings": findings,
    }


def resolve_natural_language_query(repo_root: Path, query: str) -> dict[str, Any]:
    """Resolve pergunta em linguagem natural (PT-BR/EN) via sinônimos da ontologia para SQL MEASURE() governado."""
    ont = _load_ontology(repo_root)
    q_norm = _norm(query)
    mv_source = ont["metric_view_source"]

    matched_metrics: list[dict[str, str]] = []
    for item in ont.get("business_glossary", []):
        syns = [_norm(s) for s in item.get("synonyms", [])] + [_norm(item["metric"]), _norm(item["pt_name"])]
        hit = next((s for s in sorted(syns, key=len, reverse=True) if s and s in q_norm), None)
        if hit:
            matched_metrics.append({"metric": item["metric"], "pt_name": item["pt_name"], "matched_synonym": hit, "unit": item["unit"]})

    if not matched_metrics:
        matched_metrics = [
            {"metric": "Net Revenue", "pt_name": "Receita Líquida", "matched_synonym": "default", "unit": "currency"},
            {"metric": "Completed Orders", "pt_name": "Pedidos Concluídos", "matched_synonym": "default", "unit": "integer"},
        ]

    # Detecta filtros de país via value_aliases da entidade Geography
    where_clauses: list[str] = []
    detected_filters: dict[str, Any] = {}
    geo = next((e for e in ont.get("entities", []) if e["id"] == "Geography"), {})
    for code, aliases in (geo.get("value_aliases") or {}).items():
        if any(re.search(rf"\b{re.escape(_norm(a))}\b", q_norm) for a in aliases):
            where_clauses.append(f"`Country Code` = '{code}'")
            detected_filters["country_code"] = code
            break

    # Detecta ano fiscal (2025 / 2026)
    m_year = re.search(r"\b(202[0-9])\b", q_norm)
    if m_year:
        yr = int(m_year.group(1))
        where_clauses.append(f"`Order Year` = {yr}")
        detected_filters["order_year"] = yr

    group_dims = ["`Country Code`"]
    if any(k in q_norm for k in ("data", "evolucao", "tendencia", "ytd", "acumulado")):
        group_dims = ["`Order Year`", "`Order Date`"]

    select_parts = list(group_dims)
    for m in matched_metrics:
        alias = re.sub(r"[^a-z0-9]+", "_", _norm(m["metric"])).strip("_")
        if m["unit"] == "percentage":
            select_parts.append(f"ROUND(MEASURE(`{m['metric']}`) * 100, 2) AS {alias}_pct")
        elif m["unit"] == "currency":
            select_parts.append(f"ROUND(MEASURE(`{m['metric']}`), 2) AS {alias}")
        else:
            select_parts.append(f"MEASURE(`{m['metric']}`) AS {alias}")

    where_sql = f"\nWHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    sql = f"SELECT\n  " + ",\n  ".join(select_parts) + f"\nFROM {mv_source}{where_sql}\nGROUP BY ALL\nORDER BY 1"

    return {
        "ok": True,
        "input_query": query,
        "matched_metrics": matched_metrics,
        "detected_filters": detected_filters,
        "governed_sql": sql,
        "ontology_source": "ontology/orders_ontology.yaml",
    }


def _build_expected_exports(ont: dict[str, Any], score: int, grade: str) -> dict[str, str]:
    # 1. W3C JSON-LD Knowledge Graph
    jsonld = {
        "@context": {
            "schema": "https://schema.org/",
            "dcat": "http://www.w3.org/ns/dcat#",
            "dbx": "https://databricks.com/ns/unity-catalog#",
            "name": "schema:name",
            "description": "schema:description",
        },
        "@id": f"dbx:ontology/{ont['domain']}",
        "@type": "dcat:Catalog",
        "name": f"Enterprise Data Ontology — {ont['domain']}",
        "dbx:ontologyVersion": ont["ontology_version"],
        "dbx:metricViewSource": ont["metric_view_source"],
        "dbx:genieReadinessScore": score,
        "dbx:entities": ont["entities"],
        "dbx:relationships": ont["relationships"],
        "dbx:businessGlossary": ont["business_glossary"],
    }

    # 2. Databricks Genie Agent Curated Bundle
    genie_bundle = {
        "space_name": "Orders Executive — Ontologia Governada (Metric View)",
        "domain": ont["domain"],
        "tables_and_metric_views": [ont["metric_view_source"]],
        "general_instructions": [
            f"Use exclusivamente a Unity Catalog Metric View `{ont['metric_view_source']}` com `MEASURE(...)` para responder perguntas de receita, descontos, margem e pedidos.",
            "Nunca some medidas monetárias em moedas nativas distintas (BRL, USD, MXN) sem filtro ou agrupamento por `Country Code` / `Currency Code`; para consolidado multi-país, utilize exclusivamente as medidas em BRL (`Gross Revenue (BRL)`, `Net Revenue (BRL)`, `Discount Amount (BRL)`, `Average Ticket (BRL)`) convertidas pela taxa histórica da data do pedido — BCB PTAX (USD) e Frankfurter/BCE (MXN).",
            "Nunca recalcule razões médias com AVG(); utilize sempre `MEASURE(\\`Average Ticket\\`)`, `MEASURE(\\`Gross Ticket\\`)`, `MEASURE(\\`Net Margin %\\`)` e `MEASURE(\\`Discount Rate %\\`)`.",
            "Pedidos cancelados ou estornados (CANCELLED/REFUNDED) já foram excluídos na Gold; PII de clientes está pseudonimizado em SHA-256.",
        ],
        "synonym_dictionary": {g["metric"]: g["synonyms"] for g in ont["business_glossary"]},
        "certified_questions": ont["genie_certified_questions"],
    }

    # 3. Markdown Documentation with ER Diagram & Glossary
    er_lines = "\n".join(
        f"    {r['from_entity']} }}o--|| {r['to_entity']} : \"{r['id']}\""
        for r in ont["relationships"]
    )
    ent_rows = "\n".join(
        f"| **{e['id']}** ({e['display_name']}) | `{e['uc_table']}` | `{e['primary_key']}` | `{e['pii_classification']}` | {e['grain']} |"
        for e in ont["entities"]
    )
    gloss_rows = "\n".join(
        f"| **{g['metric']}** | {g['pt_name']} | `{g['owner']}` | {', '.join(f'`{s}`' for s in g['synonyms'][:4])} | {g['definition']} |"
        for g in ont["business_glossary"]
    )
    q_blocks = "\n".join(
        f"- **{q['question']}**\n  ```sql\n  {q['sql']};\n  ```"
        for q in ont["genie_certified_questions"]
    )

    md_doc = f"""# Camada de Ontologia de Negócio & Prontidão Databricks Genie

**Domínio:** `{ont['domain']}` · **Versão da Ontologia:** `{ont['ontology_version']}` · **Owner:** `{ont['owner']}`  
**Genie & Ontology Readiness Score:** **`{score}/100 — {grade}`**  
**Artefatos exportados:** [`ontology/orders_ontology.jsonld`](../ontology/orders_ontology.jsonld) · [`ontology/genie_space_bundle.json`](../ontology/genie_space_bundle.json) · [`ontology/orders_ontology.yaml`](../ontology/orders_ontology.yaml)

---

## 1. Modelo Ontológico de Entidades & Relacionamentos

```mermaid
erDiagram
{er_lines}
```

| Entidade | Objeto Unity Catalog | Chave Primária | Classificação PII / LGPD | Granularidade |
| :--- | :--- | :--- | :--- | :--- |
{ent_rows}

---

## 2. Glossário de Negócio & Sinônimos (PT-BR / EN → UC Metric View)

| Métrica Canônica (`MEASURE()`) | Nome em Português | Owner | Sinônimos Aceitos (Genie / Busca) | Definição Oficial |
| :--- | :--- | :--- | :--- | :--- |
{gloss_rows}

---

## 3. Perguntas Certificadas para Databricks Genie Agent

{q_blocks}

---

## 4. Como Validar & Consultar via Ontologia

```bash
# 1. Validar Score de Prontidão e sincronia dos artefatos exportados (exige 100/100)
python3 scripts/ontology-engine.py validate --repo-root .

# 2. Resolver uma pergunta em português diretamente para SQL MEASURE() governado
python3 scripts/ontology-engine.py resolve --repo-root . --query "qual o faturamento líquido, desconto e margem no Brasil em 2026?"
```
"""

    return {
        "ontology/orders_ontology.jsonld": json.dumps(jsonld, indent=2, ensure_ascii=False) + "\n",
        "ontology/genie_space_bundle.json": json.dumps(genie_bundle, indent=2, ensure_ascii=False) + "\n",
        "docs/ONTOLOGY-AND-GENIE-READINESS.md": md_doc,
    }


def export_ontology_artifacts(repo_root: Path) -> dict[str, Any]:
    ont = _load_ontology(repo_root)
    # Primeiro calcula o score base (sem penalidade de drift) para gravar o score real nos artefatos
    pre = validate_ontology_readiness(repo_root)
    base_score = sum(c["weight"] for k, c in pre["checks"].items() if k != "exported_artifacts_in_sync" and c["passed"])
    base_grade = "A+ (Production Ready)" if base_score >= 95 else ("B (Needs Tuning)" if base_score >= 75 else "C (Incomplete)")

    expected_files = _build_expected_exports(ont, base_score, base_grade)
    for rel_path, content in expected_files.items():
        out_path = repo_root / rel_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(content, encoding="utf-8")

    post = validate_ontology_readiness(repo_root)
    return {
        "ok": post["ok"],
        "genie_readiness_score": post["genie_readiness_score"],
        "outputs": list(expected_files.keys()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Ontology Layer & Databricks Genie Readiness Engine")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate")
    p_val.add_argument("--repo-root", default=".")

    p_exp = sub.add_parser("export")
    p_exp.add_argument("--repo-root", default=".")

    p_res = sub.add_parser("resolve")
    p_res.add_argument("--repo-root", default=".")
    p_res.add_argument("--query", required=True)

    args = parser.parse_args()
    root = Path(args.repo_root).resolve()
    if args.cmd == "validate":
        out = validate_ontology_readiness(root)
    elif args.cmd == "export":
        out = export_ontology_artifacts(root)
    else:
        out = resolve_natural_language_query(root, args.query)

    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
