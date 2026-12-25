#!/usr/bin/env python3
"""Power BI Assessment, Ontology Impact Analyzer, KPI Portfolio (Keep/Retire) & Approved Auto-Fix Engine.

Fecha o ciclo completo de governança e evolução de relatórios:
1. `assess`: analisa PBIP/TMDL/PBIR 2.15 cruzando com a Ontologia (`ontology/orders_ontology.yaml`),
   UC Metric View e React/HTML; classifica cada indicador (`KEEP`, `KEEP_DEPENDENCY`, `OPTIMIZE`,
   `RETIRE_CANDIDATE`), calcula raio de impacto (visuais, medidas dependentes, UC/React/HTML) e
   gera um Backlog Aprovável (`assessment_backlog.yaml` + relatório Markdown).
2. `apply-approved`: aplica automaticamente SOMENTE os itens marcados com `decision: approved`
   (refatora `/` -> `DIVIDE(..., 0)`, preenche `formatString`, descontinua órfãos com guarda de
   dependência, propaga dimensões) e executa regressão comprovando 0,00% de drift nos KPIs mantidos.
3. `demo-closed-loop`: executa prova ponta a ponta em `/tmp` injetando falhas reais de lógica/órfão,
   rodando `assess`, aprovando seletivamente, executando `apply-approved` e validando 0 regressões.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import yaml

SCRIPTS_DIR = Path(__file__).resolve().parent
MEASURE_HEADER_RE = re.compile(r"^[ \t]*measure\s+(?:'([^']+)'|([^\s=]+))\s*=\s*(.*)$")
BARE_DIV_RE = re.compile(r"(?<!/)\s*/\s*(?!/)")


def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _find_downstream_measure_refs(measures: dict[str, dict[str, Any]]) -> dict[str, list[str]]:
    """Mapeia para cada medida quais OUTRAS medidas DAX dependem dela (evita aposentar dependência ativa)."""
    downstream: dict[str, list[str]] = {m: [] for m in measures}
    for mname, mdata in measures.items():
        expr = mdata["expression"]
        for ref in re.findall(r"\[([^\]]+)\]", expr):
            if ref in downstream and ref != mname and mname not in downstream[ref]:
                downstream[ref].append(mname)
    return downstream


def _strip_strings(expr: str) -> str:
    return re.sub(r'"[^"]*"', '""', expr)


def _has_bare_divide(expr: str) -> bool:
    cleaned = _strip_strings(expr)
    return bool(BARE_DIV_RE.search(cleaned))


def _rewrite_bare_divide_to_safe_divide(expr: str) -> str:
    """Converte divisão simples `A / B` em `DIVIDE(A, B, 0)` preservando clareza DAX."""
    parts = BARE_DIV_RE.split(expr.strip(), maxsplit=1)
    if len(parts) != 2:
        return expr
    num, den = parts[0].strip(), parts[1].strip()
    return f"DIVIDE({num}, {den}, 0)"


def run_assessment(
    repo_root: Path,
    project_dir: Path,
    out_plan: Path | None = None,
    out_md: Path | None = None,
) -> dict[str, Any]:
    reg = _load_mod(SCRIPTS_DIR / "pbi-regression.py", "pbi_regression")
    e2e = _load_mod(SCRIPTS_DIR / "bi-e2e-reconciliation.py", "bi_e2e_reconciliation")

    snap = reg.capture_snapshot(project_dir)
    measures = snap["measures"]
    visuals = snap["visuals"]
    downstream_refs = _find_downstream_measure_refs(measures)

    # Cruza com Ontologia + UC Metric View
    ont_path = repo_root / "ontology" / "orders_ontology.yaml"
    ont = yaml.safe_load(ont_path.read_text(encoding="utf-8")) if ont_path.exists() else {}
    ont_glossary = {g["metric"]: g for g in ont.get("business_glossary", [])}
    ont_entities = {e["id"]: e for e in ont.get("entities", [])}

    sql_path = repo_root / "src" / "databricks_factory" / "metrics" / "orders_executive.metric_view.sql"
    _, mv = e2e._parse_uc_metric_view(sql_path) if sql_path.exists() else ("", {"measures": [], "dimensions": []})
    uc_measure_names = {m["name"] for m in mv.get("measures", [])}
    uc_dim_names = {d["name"] for d in mv.get("dimensions", [])}

    # Mapa visual por medida
    vis_by_measure: dict[str, list[dict[str, str]]] = {m: [] for m in measures}
    for v in visuals:
        for mref in v.get("measures", []):
            if mref in vis_by_measure:
                vis_by_measure[mref].append({"visual_id": v["id"], "type": v["visualType"], "page": v["page"], "title": v.get("title", "")})

    kpi_portfolio: list[dict[str, Any]] = []
    improvements: list[dict[str, Any]] = []
    imp_seq = 1

    for mname in sorted(measures):
        mdata = measures[mname]
        expr = mdata["expression"]
        fmt = mdata.get("formatString", "")
        vlist = vis_by_measure.get(mname, [])
        drefs = downstream_refs.get(mname, [])
        in_ont = mname in ont_glossary
        in_uc = mname in uc_measure_names
        issues: list[str] = []

        if _has_bare_divide(expr):
            issues.append("DAX_BARE_DIVIDE")
            improvements.append({
                "id": f"IMP-{imp_seq:03d}",
                "category": "DAX_LOGIC_PERFORMANCE",
                "rule": "DAX_BARE_DIVIDE",
                "severity": "HIGH",
                "target_measure": mname,
                "target_file": mdata["file"],
                "description": f"Medida '{mname}' usa operador '/' bruto sujeito a erro de divisão por zero/Infinity.",
                "proposed_change": {"before": expr, "after": _rewrite_bare_divide_to_safe_divide(expr)},
                "blast_radius": {
                    "visuals_impacted": [v["visual_id"] for v in vlist],
                    "downstream_measures": drefs,
                    "in_ontology": in_ont,
                    "in_uc_metric_view": in_uc,
                },
                "auto_fixable": True,
                "decision": "pending",
            })
            imp_seq += 1

        if not fmt:
            issues.append("DAX_MISSING_FORMAT_STRING")
            default_fmt = "0.0%" if ("%" in mname or "rate" in mname.lower() or "ratio" in mname.lower()) else "#,##0.00"
            improvements.append({
                "id": f"IMP-{imp_seq:03d}",
                "category": "GOVERNANCE",
                "rule": "DAX_MISSING_FORMAT_STRING",
                "severity": "MEDIUM",
                "target_measure": mname,
                "target_file": mdata["file"],
                "description": f"Medida '{mname}' sem formatString padronizado no TMDL.",
                "proposed_change": {"formatString": default_fmt},
                "blast_radius": {
                    "visuals_impacted": [v["visual_id"] for v in vlist],
                    "downstream_measures": drefs,
                    "in_ontology": in_ont,
                    "in_uc_metric_view": in_uc,
                },
                "auto_fixable": True,
                "decision": "pending",
            })
            imp_seq += 1

        if not vlist and not drefs:
            recommendation = "RETIRE_CANDIDATE"
            improvements.append({
                "id": f"IMP-{imp_seq:03d}",
                "category": "KPI_PORTFOLIO",
                "rule": "RETIRE_UNUSED_MEASURE",
                "severity": "LOW",
                "target_measure": mname,
                "target_file": mdata["file"],
                "description": f"Medida '{mname}' tem 0 visuais e 0 medidas dependentes — candidata segura a descontinuação.",
                "proposed_change": {"action": "remove_measure_from_tmdl"},
                "blast_radius": {
                    "visuals_impacted": [],
                    "downstream_measures": [],
                    "in_ontology": in_ont,
                    "in_uc_metric_view": in_uc,
                },
                "auto_fixable": True,
                "decision": "pending",
            })
            imp_seq += 1
        elif not vlist and drefs:
            recommendation = "KEEP_DEPENDENCY"
        elif issues:
            recommendation = "OPTIMIZE"
        else:
            recommendation = "KEEP"

        kpi_portfolio.append({
            "measure": mname,
            "ontology_pt_name": ont_glossary.get(mname, {}).get("pt_name", "Não mapeado na Ontologia"),
            "ontology_owner": ont_glossary.get(mname, {}).get("owner", "unassigned"),
            "visuals_count": len(vlist),
            "downstream_measures": drefs,
            "in_ontology": in_ont,
            "in_uc_metric_view": in_uc,
            "issues": issues,
            "recommendation": recommendation,
            "decision": "keep" if recommendation != "RETIRE_CANDIDATE" else "pending_review",
        })

    # Verifica achados estruturais adicionais (relacionamentos bidirecionais, tabela calendário)
    for f in snap["gate"].get("findings", []):
        if f["rule"] in ("BIDIRECTIONAL_REL", "MISSING_DATE_TABLE", "HARDCODED_SECRET"):
            improvements.append({
                "id": f"IMP-{imp_seq:03d}",
                "category": "PERFORMANCE_GOVERNANCE",
                "rule": f["rule"],
                "severity": f["severity"],
                "target_measure": None,
                "target_file": f.get("target", ""),
                "description": f["message"],
                "proposed_change": {"action": "manual_model_review"},
                "blast_radius": {"visuals_impacted": [], "downstream_measures": [], "in_ontology": True, "in_uc_metric_view": False},
                "auto_fixable": False,
                "decision": "pending",
            })
            imp_seq += 1

    # Sugestões de novas dimensões baseadas na Ontologia / Gold vs UC Metric View
    suggested_dimensions = []
    if "Order Month" not in uc_dim_names:
        suggested_dimensions.append({
            "dimension": "Order Month",
            "uc_expr": "DATE_FORMAT(order_date, 'yyyy-MM')",
            "ontology_entity": "FiscalCalendar",
            "benefit": "Habilita comparativo mensal (MoM) no Power BI, UC Metric View, Genie e React.",
        })

    rel_project_dir = (
        project_dir.relative_to(repo_root).as_posix()
        if project_dir.is_relative_to(repo_root)
        else project_dir.name
    )
    plan = {
        "ok": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project_dir": rel_project_dir,
        "ontology_domain": ont.get("domain", "unknown"),
        "ontology_entities_count": len(ont_entities),
        "summary": {
            "measures_total": len(measures),
            "keep": sum(1 for k in kpi_portfolio if k["recommendation"] == "KEEP"),
            "keep_dependency": sum(1 for k in kpi_portfolio if k["recommendation"] == "KEEP_DEPENDENCY"),
            "optimize": sum(1 for k in kpi_portfolio if k["recommendation"] == "OPTIMIZE"),
            "retire_candidates": sum(1 for k in kpi_portfolio if k["recommendation"] == "RETIRE_CANDIDATE"),
            "improvements_total": len(improvements),
            "auto_fixable_count": sum(1 for i in improvements if i["auto_fixable"]),
            "layout_issues_count": len(snap["layout_issues"]),
        },
        "kpi_portfolio": kpi_portfolio,
        "improvements": improvements,
        "suggested_dimensions": suggested_dimensions,
    }

    if out_plan:
        out_plan.parent.mkdir(parents=True, exist_ok=True)
        out_plan.write_text(yaml.safe_dump(plan, sort_keys=False, allow_unicode=True), encoding="utf-8")

    if out_md:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        kpi_rows = "\n".join(
            f"| **{k['measure']}** | {k['ontology_pt_name']} | `{k['ontology_owner']}` | `{k['visuals_count']}` | {', '.join(f'`{d}`' for d in k['downstream_measures']) or '—'} | `{'SIM' if k['in_uc_metric_view'] else 'NÃO'}` | **`{k['recommendation']}`** |"
            for k in kpi_portfolio
        )
        imp_rows = "\n".join(
            f"| `{i['id']}` | `{i['rule']}` | `{i['severity']}` | `{i.get('target_measure') or i.get('target_file')}` | `{i['auto_fixable']}` | `{i['decision']}` | {i['description']} |"
            for i in improvements
        ) or "| — | — | — | — | — | — | Nenhum desvio de lógica, performance ou medida órfã detectado! |"

        dim_rows = "\n".join(
            f"| **{d['dimension']}** | `{d['uc_expr']}` | `{d['ontology_entity']}` | {d['benefit']} |"
            for d in suggested_dimensions
        ) or "| — | — | — | Todas as dimensões recomendadas já existem na Metric View. |"

        md = f"""# Assessment de Power BI, Portfólio de KPIs (Keep/Retire) & Raio de Impacto Ontológico

**Projeto analisado:** `{project_dir.name}` · **Ontologia vinculada:** `{ont.get('domain', 'commercial-orders')}` (`{len(ont_entities)}` entidades)  
**Resumo do Portfólio:** `{plan['summary']['measures_total']}` medidas · `KEEP: {plan['summary']['keep']}` · `KEEP_DEPENDENCY: {plan['summary']['keep_dependency']}` · `OPTIMIZE: {plan['summary']['optimize']}` · `RETIRE_CANDIDATE: {plan['summary']['retire_candidates']}`  
**Melhorias detectadas:** `{plan['summary']['improvements_total']}` (`{plan['summary']['auto_fixable_count']}` auto-corrigíveis mediante aprovação humana)

---

## 1. Matriz de Portfólio de Indicadores (Manter × Otimizar × Descontinuar)

> **Proteção de dependência:** medidas com `0` visuais diretos mas usadas por outras medidas DAX (ex.: `Gross Revenue` usada por `Net Margin %` e `Discount Amount`) são classificadas como **`KEEP_DEPENDENCY`** e protegidas contra remoção acidental.

| Indicador (TMDL) | Termo Ontologia (PT-BR) | Owner | Visuais PBIR | Medidas Dependentes | Na UC Metric View | Recomendação |
| :--- | :--- | :--- | :---: | :--- | :---: | :---: |
{kpi_rows}

---

## 2. Backlog de Melhorias (Performance, Lógica DAX & Portfólio)

Para aplicar melhorias automaticamente, edite `decision: approved` no arquivo YAML de backlog e rode `scripts/pbi-assessment.py apply-approved`.

| ID | Regra | Severidade | Alvo | Auto-Fix | Decisão | Diagnóstico |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
{imp_rows}

---

## 3. Novas Dimensões Sugeridas pela Ontologia

| Nova Dimensão | Expressão UC Metric View | Entidade Ontológica | Benefício |
| :--- | :--- | :--- | :--- |
{dim_rows}

---

## 4. Como Executar o Ciclo Fechado (Assessment → Aprovação → Auto-Fix → Regressão)

```bash
# 1. Gerar Assessment + Backlog Aprovável
python3 scripts/pbi-assessment.py assess --repo-root . --project-dir bi/orders_executive_rebuilt \\
  --out-plan docs/POWERBI-ASSESSMENT-BACKLOG.yaml --out-md docs/POWERBI-ASSESSMENT-REPORT.md

# 2. (Humano revisa e altera `decision: approved` nos itens desejados)
# 3. Aplicar SOMENTE os itens aprovados + rodar Regressão automática (0% drift)
python3 scripts/pbi-assessment.py apply-approved --repo-root . --project-dir bi/orders_executive_rebuilt \\
  --plan docs/POWERBI-ASSESSMENT-BACKLOG.yaml

# 4. Rodar demonstração ponta a ponta isolada (com injeção de falhas + aprovação + auto-fix + 0% drift)
python3 scripts/pbi-assessment.py demo-closed-loop --repo-root .
```
"""
        out_md.write_text(md, encoding="utf-8")

    return plan


def _remove_measure_from_tmdl(project_dir: Path, measure_name: str) -> str:
    sem_dirs = [p for p in project_dir.iterdir() if p.is_dir() and p.name.endswith(".SemanticModel")]
    for tmdl in sorted((sem_dirs[0] / "definition").rglob("*.tmdl")):
        lines = tmdl.read_text(encoding="utf-8").splitlines()
        out_lines: list[str] = []
        i = 0
        removed = False
        while i < len(lines):
            m = MEASURE_HEADER_RE.match(lines[i])
            if m and (m.group(1) or m.group(2)) == measure_name:
                removed = True
                i += 1
                while i < len(lines):
                    ln = lines[i]
                    if re.match(r"^\t(?:measure|column|partition|hierarchy)\b", ln) or (ln and not ln[0].isspace()):
                        break
                    i += 1
                continue
            out_lines.append(lines[i])
            i += 1
        if removed:
            tmdl.write_text("\n".join(out_lines).rstrip() + "\n", encoding="utf-8")
            return tmdl.relative_to(project_dir).as_posix()
    raise ValueError(f"Medida '{measure_name}' não encontrada para remoção.")


def apply_approved_improvements(
    repo_root: Path,
    project_dir: Path,
    plan_path: Path,
) -> dict[str, Any]:
    reg = _load_mod(SCRIPTS_DIR / "pbi-regression.py", "pbi_regression")
    plan = yaml.safe_load(plan_path.read_text(encoding="utf-8"))
    baseline_snap = reg.capture_snapshot(project_dir)

    applied: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    expected_changed: set[str] = set()
    allow_breaking = False

    for item in plan.get("improvements", []):
        decision = str(item.get("decision", "pending")).lower()
        if decision != "approved":
            skipped.append({"id": item["id"], "rule": item["rule"], "decision": decision})
            continue
        if not item.get("auto_fixable"):
            skipped.append({"id": item["id"], "rule": item["rule"], "reason": "manual_review_required"})
            continue

        rule = item["rule"]
        mname = item.get("target_measure")

        if rule == "DAX_BARE_DIVIDE" and mname:
            new_expr = item["proposed_change"]["after"]
            reg.update_measure_in_pbip(project_dir, mname, new_expr)
            applied.append({"id": item["id"], "rule": rule, "target": mname, "new_expression": new_expr})

        elif rule == "DAX_MISSING_FORMAT_STRING" and mname:
            cur_measures = reg._parse_tmdl_measures(project_dir)
            if mname in cur_measures:
                new_fmt = item["proposed_change"]["formatString"]
                reg.update_measure_in_pbip(project_dir, mname, cur_measures[mname]["expression"], new_format_string=new_fmt)
                applied.append({"id": item["id"], "rule": rule, "target": mname, "formatString": new_fmt})

        elif rule == "RETIRE_UNUSED_MEASURE" and mname:
            # Guarda de segurança antes de remover: confirma 0 visuais e 0 medidas dependentes
            cur_snap = reg.capture_snapshot(project_dir)
            drefs = _find_downstream_measure_refs(cur_snap["measures"]).get(mname, [])
            vis_refs = [v["id"] for v in cur_snap["visuals"] if mname in v.get("measures", [])]
            if drefs or vis_refs:
                skipped.append({"id": item["id"], "rule": rule, "target": mname, "reason": f"blocked_by_active_refs: visuals={vis_refs}, measures={drefs}"})
                continue
            rel_file = _remove_measure_from_tmdl(project_dir, mname)
            allow_breaking = True
            applied.append({"id": item["id"], "rule": rule, "target": mname, "removed_from": rel_file})

    after_snap = reg.capture_snapshot(project_dir)
    diff_res = reg.compare_snapshots(baseline_snap, after_snap, expected_changed=expected_changed, allow_breaking=allow_breaking)
    post_assess = run_assessment(repo_root, project_dir)

    return {
        "ok": after_snap["ok"] and diff_res["ok"],
        "applied_count": len(applied),
        "skipped_count": len(skipped),
        "applied": applied,
        "skipped": skipped,
        "regression_after_apply": diff_res["summary"],
        "remaining_auto_fixable_issues": post_assess["summary"]["auto_fixable_count"],
    }


def run_closed_loop_demo(repo_root: Path) -> dict[str, Any]:
    """Prova completa em `/tmp`: injeta 3 problemas reais → Assess → Aprova seletivamente → Auto-Fix → Regressão 0% drift."""
    with tempfile.TemporaryDirectory(prefix="pbi-assessment-loop-") as tmp:
        tmp_path = Path(tmp)
        work_pbip = tmp_path / "OrdersExecutiveLegacy"
        shutil.copytree(repo_root / "bi" / "orders_executive_rebuilt", work_pbip)

        # Injeta 2 medidas legadas problemáticas:
        # 1) Legacy Margin Ratio: usa `/` bruto (DAX_BARE_DIVIDE) E sem formatString (DAX_MISSING_FORMAT_STRING) + usada em um novo card
        # 2) Orphan Legacy KPI: 0 visuais e 0 dependentes (RETIRE_CANDIDATE)
        tmdl_path = work_pbip / "OrdersExecutiveRebuilt.SemanticModel" / "definition" / "tables" / "gold_orders_daily.tmdl"
        orig_txt = tmdl_path.read_text(encoding="utf-8")
        injected = (
            "\n\tmeasure 'Legacy Margin Ratio' = [Net Revenue] / [Gross Revenue]\n"
            "\t\tdisplayFolder: \"99. Legado\"\n\n"
            "\tmeasure 'Orphan Legacy KPI' = COALESCE(SUM(gold_orders_daily[completed_orders]), 0)\n"
            "\t\tformatString: \"#,##0\"\n"
            "\t\tdisplayFolder: \"99. Legado\"\n"
        )
        m_col = re.search(r"^\tcolumn\s+", orig_txt, re.M)
        assert m_col
        tmdl_path.write_text(orig_txt[: m_col.start()] + injected + "\n" + orig_txt[m_col.start() :], encoding="utf-8")

        # Vincula Legacy Margin Ratio a um cardVisual PBIR (sobra apenas Orphan Legacy KPI como realmente órfã)
        page_dir = work_pbip / "OrdersExecutiveRebuilt.Report" / "definition" / "pages" / "overview"
        vis_json = page_dir / "visuals" / "kpi99legacyratio0001" / "visual.json"
        vis_json.parent.mkdir(parents=True, exist_ok=True)
        pdata = json.loads((page_dir / "page.json").read_text(encoding="utf-8"))
        y_pos = int(pdata["height"]) + 16
        pdata["height"] = y_pos + 172
        (page_dir / "page.json").write_text(json.dumps(pdata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        vis_json.write_text(
            json.dumps(
                {
                    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.15.0/schema.json",
                    "name": "kpi99legacyratio0001",
                    "position": {"x": 32, "y": y_pos, "z": 19000, "width": 230, "height": 140, "tabOrder": 19000},
                    "visual": {
                        "visualType": "cardVisual",
                        "query": {
                            "queryState": {
                                "Data": {
                                    "projections": [
                                        {
                                            "field": {"Measure": {"Expression": {"SourceRef": {"Entity": "gold_orders_daily"}}, "Property": "Legacy Margin Ratio"}},
                                            "queryRef": "gold_orders_daily.Legacy Margin Ratio",
                                            "nativeQueryRef": "Legacy Margin Ratio",
                                        }
                                    ]
                                }
                            }
                        },
                    },
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        # Passo 1: Assessment inicial (deve detectar DAX_BARE_DIVIDE, DAX_MISSING_FORMAT_STRING e RETIRE_UNUSED_MEASURE)
        plan_file = tmp_path / "backlog.yaml"
        before_plan = run_assessment(repo_root, work_pbip, out_plan=plan_file)
        detected_rules = sorted(i["rule"] for i in before_plan["improvements"])

        # Passo 2: Aprovação humana seletiva no backlog (aprova as 3 melhorias)
        loaded_plan = yaml.safe_load(plan_file.read_text(encoding="utf-8"))
        for imp in loaded_plan["improvements"]:
            if imp["auto_fixable"]:
                imp["decision"] = "approved"
        plan_file.write_text(yaml.safe_dump(loaded_plan, sort_keys=False, allow_unicode=True), encoding="utf-8")

        # Passo 3: Auto-Fix governado + Regressão (0% drift nos KPIs mantidos)
        apply_res = apply_approved_improvements(repo_root, work_pbip, plan_file)

        ok = (
            apply_res["ok"]
            and "DAX_BARE_DIVIDE" in detected_rules
            and "DAX_MISSING_FORMAT_STRING" in detected_rules
            and "RETIRE_UNUSED_MEASURE" in detected_rules
            and apply_res["applied_count"] == 3
            and apply_res["remaining_auto_fixable_issues"] == 0
            and apply_res["regression_after_apply"]["numeric_diffs_count"] == 0
            and apply_res["regression_after_apply"]["regressions_count"] == 0
        )

        return {
            "ok": ok,
            "suite": "ontology-guided-assessment-closed-loop",
            "detected_rules_before": detected_rules,
            "applied_count": apply_res["applied_count"],
            "applied_changes": apply_res["applied"],
            "remaining_auto_fixable_issues": apply_res["remaining_auto_fixable_issues"],
            "regression_after_apply": apply_res["regression_after_apply"],
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="Power BI Assessment, KPI Portfolio & Approved Auto-Fix Engine")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_as = sub.add_parser("assess")
    p_as.add_argument("--repo-root", default=".")
    p_as.add_argument("--project-dir", default="bi/orders_executive_rebuilt")
    p_as.add_argument("--out-plan", default=None)
    p_as.add_argument("--out-md", default=None)

    p_ap = sub.add_parser("apply-approved")
    p_ap.add_argument("--repo-root", default=".")
    p_ap.add_argument("--project-dir", required=True)
    p_ap.add_argument("--plan", required=True)

    p_dm = sub.add_parser("demo-closed-loop")
    p_dm.add_argument("--repo-root", default=".")

    args = parser.parse_args()
    root = Path(args.repo_root).resolve()

    if args.cmd == "assess":
        out = run_assessment(
            root,
            (root / args.project_dir).resolve(),
            out_plan=(root / args.out_plan).resolve() if args.out_plan else None,
            out_md=(root / args.out_md).resolve() if args.out_md else None,
        )
    elif args.cmd == "apply-approved":
        out = apply_approved_improvements(root, Path(args.project_dir).resolve(), Path(args.plan).resolve())
    else:
        out = run_closed_loop_demo(root)

    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
