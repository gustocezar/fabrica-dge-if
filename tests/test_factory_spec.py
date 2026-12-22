"""Testes de integridade da Especificação Formal e do Blueprint da Fábrica."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "validate-factory-spec.py"


def _load_validator():
    spec = spec_from_file_location("validate_factory_spec", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def test_factory_blueprint_is_valid_and_complete():
    validator = _load_validator()
    result = validator.validate_factory_spec(REPO_ROOT)
    assert result["ok"] is True, f"Erros na Spec da Fábrica: {result['errors']}"
    assert result["factory_id"] == "fabrica-dge-if"
    assert result["layers_count"] == 5
    assert result["gates_count"] >= 6
    assert result["checked_paths_count"] >= 20
