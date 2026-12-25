"""Testes do Raw Intake Inventory & Delta Scanner (subpastas, NEW/MODIFIED/UNCHANGED/DELETED)."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "intake-inventory.py"


def _load_mod():
    spec = spec_from_file_location("intake_inventory", SCRIPT_PATH)
    module = module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def test_incremental_intake_tracks_subfolders_and_saves_tokens(tmp_path: Path):
    mod = _load_mod()
    raw = tmp_path / "docs" / "raw_notes"
    (raw / "comercial").mkdir(parents=True)
    (raw / "atas").mkdir(parents=True)

    f1 = raw / "comercial" / "pedidos.md"
    f2 = raw / "atas" / "reuniao-01.md"
    f1.write_text("# Pedidos\nRegra inicial de receita.\n", encoding="utf-8")
    f2.write_text("# Ata 01\nDefinicao de SLA D+1.\n", encoding="utf-8")

    # 1. Scan inicial -> 2 NEW
    r1 = mod.scan_intake(tmp_path)
    assert r1["counts"]["new"] == 2
    assert r1["counts"]["unchanged"] == 0

    # 2. Marcar como processados pelo contrato IW-001 -> 0 delta, tokens economizados
    mod.mark_processed(tmp_path, "IW-001")
    r2 = mod.scan_intake(tmp_path)
    assert r2["counts"]["delta_to_read"] == 0
    assert r2["counts"]["unchanged"] == 2
    assert r2["finops"]["skipped_bytes"] > 0

    # 3. Editar 1 arquivo e adicionar 1 novo em outra subpasta -> 1 MODIFIED (apontando IW-001) + 1 NEW + 1 UNCHANGED
    f1.write_text("# Pedidos\nRegra atualizada com frete.\n", encoding="utf-8")
    (raw / "erp").mkdir(parents=True)
    (raw / "erp" / "schema.yaml").write_text("table: orders\n", encoding="utf-8")

    r3 = mod.scan_intake(tmp_path)
    assert r3["counts"]["new"] == 1
    assert r3["counts"]["modified"] == 1
    assert r3["counts"]["unchanged"] == 1
    mod_item = next(x for x in r3["delta_files"] if x["status"] == "MODIFIED")
    assert "IW-001" in mod_item["affected_contracts"]

    # 4. Remover arquivo antigo -> DELETED rastreado
    f2.unlink()
    r4 = mod.scan_intake(tmp_path)
    assert r4["counts"]["deleted"] == 1
    assert "IW-001" in r4["deleted_files"][0]["affected_contracts"]
