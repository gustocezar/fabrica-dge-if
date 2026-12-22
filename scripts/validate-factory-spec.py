#!/usr/bin/env python3
"""Valida a integridade da Spec Formal e do Blueprint declarativo da fábrica."""

from __future__ import annotations

import json
import sys
from pathlib import Path
import yaml


def validate_factory_spec(repo_root: Path) -> dict:
    blueprint_path = repo_root / "docs" / "spec" / "factory-blueprint.yaml"
    errors: list[str] = []

    if not blueprint_path.exists():
        return {
            "ok": False,
            "blueprint": str(blueprint_path),
            "errors": ["Arquivo docs/spec/factory-blueprint.yaml não encontrado."],
        }

    try:
        data = yaml.safe_load(blueprint_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {
            "ok": False,
            "blueprint": str(blueprint_path),
            "errors": [f"Falha ao parsear YAML: {exc}"],
        }

    if not isinstance(data, dict):
        return {
            "ok": False,
            "blueprint": str(blueprint_path),
            "errors": ["Conteúdo do blueprint deve ser um objeto YAML."],
        }

    for field in ("spec_version", "factory_id", "name", "paradigm", "license", "layers", "gates", "scripts", "required_paths"):
        if not data.get(field):
            errors.append(f"Campo obrigatório ausente ou vazio no blueprint: '{field}'.")

    checked_paths: set[str] = set()

    for rel in data.get("required_paths", []) or []:
        checked_paths.add(rel)
        if not (repo_root / rel).exists():
            errors.append(f"required_path ausente no repositório: {rel}")

    for layer in data.get("layers", []) or []:
        for rel in layer.get("paths", []) or []:
            checked_paths.add(rel)
            if not (repo_root / rel).exists():
                errors.append(f"path ausente na layer {layer.get('id')}: {rel}")

    for script_name, rel in (data.get("scripts", {}) or {}).items():
        checked_paths.add(rel)
        if not (repo_root / rel).exists():
            errors.append(f"script ausente ({script_name}): {rel}")

    layer_ids = [layer.get("id") for layer in (data.get("layers", []) or [])]
    for expected_layer in ("L1", "L2", "L3", "L4", "L5"):
        if expected_layer not in layer_ids:
            errors.append(f"Layer obrigatória ausente: {expected_layer}")

    return {
        "ok": len(errors) == 0,
        "factory_id": data.get("factory_id"),
        "spec_version": data.get("spec_version"),
        "layers_count": len(layer_ids),
        "gates_count": len(data.get("gates", []) or []),
        "checked_paths_count": len(checked_paths),
        "errors": errors,
    }


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    result = validate_factory_spec(repo_root)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
