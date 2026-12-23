#!/usr/bin/env python3
"""Adiciona um novo indicador DAX (TMDL) + cardVisual PBIR oficial (2.15.0) via código.

Calcula automaticamente uma posição (x, y) livre na página PBIR sem sobrepor
visuais existentes e valida tudo imediatamente via `pbi-tmdl-gate.py --strict`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

PBIR_VISUAL_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.15.0/schema.json"


def _load_gate(script_dir: Path):
    gate_path = script_dir / "pbi-tmdl-gate.py"
    spec = spec_from_file_location("pbi_tmdl_gate", gate_path)
    mod = module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _find_free_card_position(visuals_dir: Path, page_w: float = 1280, card_w: float = 230, card_h: float = 140) -> tuple[float, float, int]:
    boxes: list[tuple[float, float, float, float]] = []
    max_z = 1000
    if visuals_dir.exists():
        for vj in visuals_dir.rglob("visual.json"):
            try:
                vd = json.loads(vj.read_text(encoding="utf-8"))
                pos = vd.get("position", {})
                x, y = float(pos.get("x", 0)), float(pos.get("y", 0))
                w, h = float(pos.get("width", 100)), float(pos.get("height", 80))
                boxes.append((x, y, x + w, y + h))
                max_z = max(max_z, int(pos.get("z", 1000)))
            except Exception:
                continue

    def overlaps(x: float, y: float) -> bool:
        for bx1, by1, bx2, by2 in boxes:
            if not (x + card_w + 12 <= bx1 or x >= bx2 + 12 or y + card_h + 12 <= by1 or y >= by2 + 12):
                return True
        return False

    for row in range(12):
        y = 32 + row * (card_h + 24)
        for col in range(5):
            x = 32 + col * (card_w + 16)
            if x + card_w <= page_w - 20 and not overlaps(x, y):
                return x, y, max_z + 1000
    max_y = max((b[3] for b in boxes), default=32)
    return 32, max_y + 24, max_z + 1000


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
    m_table = re.search(r"^[ \t]*table\s+(?:'([^']+)'|([^\s]+))", original, re.M)
    entity = (m_table.group(1) or m_table.group(2)) if m_table else tmdl_path.stem

    quoted_name = f"'{measure_name}'" if " " in measure_name or "%" in measure_name else measure_name
    if re.search(rf"^[ \t]*measure\s+(?:'{re.escape(measure_name)}'|{re.escape(measure_name)})\s*=", original, re.M):
        raise ValueError(f"Medida '{measure_name}' já existe em {tmdl_path.name}.")

    block = (
        f"\n\tmeasure {quoted_name} = {dax_expression.strip()}\n"
        f'\t\tformatString: "{format_string}"\n'
        f'\t\tdisplayFolder: "{display_folder}"\n'
    )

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
            page_dir = rep_dirs[0] / "definition" / "pages" / add_card_page
            page_json = page_dir / "page.json"
            if page_json.exists():
                pdata = json.loads(page_json.read_text(encoding="utf-8"))
                visuals_dir = page_dir / "visuals"
                x, y, z_idx = _find_free_card_position(visuals_dir, float(pdata.get("width", 1280)))
                vis_id = f"kpi{uuid.uuid4().hex[:17]}"
                vis_path = visuals_dir / vis_id / "visual.json"
                vis_path.parent.mkdir(parents=True, exist_ok=True)
                vis_payload = {
                    "$schema": PBIR_VISUAL_SCHEMA,
                    "name": vis_id,
                    "position": {"x": x, "y": y, "z": z_idx, "height": 140, "width": 230, "tabOrder": z_idx},
                    "visual": {
                        "visualType": "cardVisual",
                        "query": {
                            "queryState": {
                                "Data": {
                                    "projections": [
                                        {
                                            "field": {
                                                "Measure": {
                                                    "Expression": {"SourceRef": {"Entity": entity}},
                                                    "Property": measure_name,
                                                }
                                            },
                                            "queryRef": f"{entity}.{measure_name}",
                                            "nativeQueryRef": measure_name,
                                        }
                                    ]
                                }
                            }
                        },
                        "visualContainerObjects": {
                            "title": [
                                {
                                    "properties": {
                                        "show": {"expr": {"Literal": {"Value": "true"}}},
                                        "text": {"expr": {"Literal": {"Value": f"'{card_title or measure_name}'"}}},
                                    }
                                }
                            ]
                        },
                    },
                }
                vis_path.write_text(json.dumps(vis_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                needed_h = int(y + 140 + 32)
                if needed_h > int(pdata.get("height", 720)):
                    pdata["height"] = needed_h
                    page_json.write_text(json.dumps(pdata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                card_added = str(vis_path.relative_to(project_dir))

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
    parser = argparse.ArgumentParser(description="Adiciona indicador DAX + cardVisual PBIR oficial (2.15.0) via código")
    parser.add_argument("--project-dir", default="bi/orders_executive")
    parser.add_argument("--table-file", default="gold_orders_daily.tmdl")
    parser.add_argument("--name", required=True)
    parser.add_argument("--expression", required=True)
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
