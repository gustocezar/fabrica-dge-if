#!/usr/bin/env python3
"""Adiciona um novo indicador DAX (TMDL) + card KPI (PBIR) 100% via código.

Permite evoluir projetos Power BI PBIP sem abrir o Power BI Desktop, com
governança no Git e validação automática imediata via `pbi-tmdl-gate.py`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _load_gate(script_dir: Path):
    gate_path = script_dir / "pbi-tmdl-gate.py"
    spec = spec_from_file_location("pbi_tmdl_gate", gate_path)
    mod = module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def add_measure_and_card(
    project_dir: Path,
    table_file: str,
    measure_name: str,
    dax_expression: str,
    format_string: str = "#,##0.00",
    display_folder: str = "05. Novos Indicadores",
    add_card_page: str | None = "overview",
    card_title: str | None = None,
    card_format: str = "currency",
) -> dict:
    sem_dirs = [p for p in project_dir.iterdir() if p.is_dir() and p.name.endswith(".SemanticModel")]
    if not sem_dirs:
        raise FileNotFoundError(f"Nenhuma pasta *.SemanticModel encontrada em {project_dir}")

    tmdl_path = sem_dirs[0] / "definition" / "tables" / table_file
    if not tmdl_path.exists():
        raise FileNotFoundError(f"Arquivo TMDL não encontrado: {tmdl_path}")

    original = tmdl_path.read_text(encoding="utf-8")
    quoted_name = f"'{measure_name}'" if " " in measure_name or "%" in measure_name else measure_name
    if re.search(rf"^[ \t]*measure\s+(?:'{re.escape(measure_name)}'|{re.escape(measure_name)})\s*=", original, re.M):
        raise ValueError(f"Medida '{measure_name}' já existe em {tmdl_path.name}.")

    block = (
        f"\n\tmeasure {quoted_name} = {dax_expression.strip()}\n"
        f'\t\tformatString: "{format_string}"\n'
        f'\t\tdisplayFolder: "{display_folder}"\n'
    )

    # Inserir antes da primeira definição de column ou partition
    match = re.search(r"^\t(?:column|partition)\s+", original, re.M)
    if match:
        updated = original[: match.start()] + block + "\n" + original[match.start() :]
    else:
        updated = original.rstrip() + "\n" + block
    tmdl_path.write_text(updated, encoding="utf-8")

    card_added = None
    if add_card_page:
        rep_dirs = [p for p in project_dir.iterdir() if p.is_dir() and p.name.endswith(".Report")]
        if rep_dirs:
            page_path = rep_dirs[0] / "definition" / "pages" / add_card_page / "page.json"
            if page_path.exists():
                pdata = json.loads(page_path.read_text(encoding="utf-8"))
                slug = re.sub(r"[^a-z0-9]+", "-", measure_name.lower()).strip("-")
                new_visual = {
                    "id": f"kpi-{slug}",
                    "type": "card",
                    "title": card_title or measure_name,
                    "measure": measure_name,
                    "format": card_format,
                }
                pdata.setdefault("visuals", []).append(new_visual)
                page_path.write_text(json.dumps(pdata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                card_added = str(page_path.relative_to(project_dir))

    gate = _load_gate(Path(__file__).resolve().parent)
    gate_result = gate.validate_pbip(project_dir, strict=True)
    return {
        "ok": gate_result["ok"],
        "tmdl_updated": str(tmdl_path.relative_to(project_dir)),
        "measure_added": measure_name,
        "card_added": card_added,
        "gate": gate_result,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Adiciona indicador DAX + card PBIR 100% via código")
    parser.add_argument("--project-dir", default="bi/orders_executive")
    parser.add_argument("--table-file", default="gold_orders_daily.tmdl")
    parser.add_argument("--name", required=True, help="Nome da medida DAX")
    parser.add_argument("--expression", required=True, help="Expressão DAX (use DIVIDE ao invés de /)")
    parser.add_argument("--format-string", default="R$ #,##0.00")
    parser.add_argument("--folder", default="05. Novos Indicadores")
    parser.add_argument("--page", default="overview")
    parser.add_argument("--title", default=None)
    parser.add_argument("--card-format", default="currency")
    args = parser.parse_args()

    out = add_measure_and_card(
        project_dir=Path(args.project_dir).resolve(),
        table_file=args.table_file,
        measure_name=args.name,
        dax_expression=args.expression,
        format_string=args.format_string,
        display_folder=args.folder,
        add_card_page=args.page or None,
        card_title=args.title,
        card_format=args.card_format,
    )
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
