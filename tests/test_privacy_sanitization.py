"""Privacy, MIT License & Test-Safety Gate (TDD): bloqueia URLs/IDs reais de workspace e execuções Databricks, e-mail pessoal, caminhos locais e exige metadados MIT."""

from __future__ import annotations

import json
import subprocess
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

# Padrões proibidos construídos dinamicamente para o próprio teste nunca conter literais sensíveis
FORBIDDEN_PATTERNS: list[tuple[str, str]] = [
    ("Real Databricks workspace host", "dbc-" + "15c48c79-7aa2"),
    ("Real SQL Warehouse ID", "5f010b83" + "96e591fb"),
    ("Real Databricks App workspace ID", "74746459" + "27052439"),
    ("Real Genie Space ID", "01f1fedb" + "17aa127bbec913882df6b7d7"),
    ("Personal email address", "gustocezar" + "@gmail.com"),
    ("Local developer home path", "/Users/" + "augustosilva"),
    ("Local developer Whyloom actor", "human:" + "augustosilva"),
    ("Local developer hostname", "Augustos-" + "MacBook-Air"),
    ("Real Databricks Pipeline ID", "d91d6bef-" + "bb81-4479-8271-50928074b950"),
    ("Real Databricks Update ID (v2)", "0e496ba2-" + "929b-4070-bf6f-6d5b51142183"),
    ("Real Databricks Update ID (v5)", "6b6a737e-" + "e258-405b-8851-6871e4e5944d"),
    ("Real Databricks App Deployment ID (r3)", "01f20177" + "13321cbdb64ffb5f530149ce"),
    ("Real Databricks App Deployment ID (r4)", "01f20257" + "61f41ad79a0e11563a47afaf"),
    ("Real Genie Conversation ID", "01f2012d" + "cfff10ca9d0ef72d31c278e3"),
    ("Real Genie Message ID", "01f2012d" + "d014105bb3f90919ecbf4feb"),
    ("Real Genie SQL Statement ID", "01f2012d-" + "d165-1dd5-80f3-4ff9d8792267"),
    ("Real Databricks Statement ID prefix (v2a)", "01f1febc-" + "e87f-12d2"),
    ("Real Databricks Statement ID prefix (v2b)", "01f1febc-" + "f2ea-15d9"),
    ("Real Databricks Statement ID prefix (v2c)", "01f1febd-" + "8b0c-1b27"),
    ("Real Databricks Statement ID prefix (v2d)", "01f1febd-" + "8d72-184a"),
    ("Real Databricks Statement ID prefix (v2e)", "01f1febd-" + "8f5a-1fa2"),
    ("Real Databricks Statement ID prefix (v2f)", "01f1febd-" + "91ee-1cad"),
    ("Real Databricks Statement ID prefix (v2g)", "01f1febd-" + "a361-181c"),
    ("Real Databricks Statement ID prefix (cat1)", "01f1fed4-" + "a091-18cd"),
    ("Real Databricks Statement ID prefix (cat2)", "01f1fed4-" + "a2d7-1e76"),
    ("Real Databricks Statement ID prefix (cat3)", "01f1fed4-" + "a3d6-1709"),
    ("Real Databricks Deployment ID", "22411979" + "02542020"),
    ("Real Databricks Job ID", "56532164" + "2613363"),
    ("Real Databricks Run ID (v2)", "37351223" + "9228259"),
    ("Real Databricks Run ID (r2-orch)", "35245628" + "3691536"),
    ("Real Databricks Run ID (r2-mv)", "65244183" + "6328828"),
    ("Real Databricks Run ID (r2-fx)", "67690538" + "8144495"),
    ("Real Databricks Run ID (r2-mv2)", "27011719" + "0928676"),
    ("Real Databricks Run ID (r2-finops)", "70500715" + "665186"),
    ("Real Databricks Run ID (r3-fx)", "48339652" + "0182273"),
    ("Real Databricks Run ID (r3-orch)", "47019607" + "29550"),
    ("Real Databricks Run ID (r3-mv)", "58933340" + "579832"),
    ("Real Databricks Run ID (r3-finops)", "11977296" + "0587236"),
    ("Real Databricks Run ID (r4-mv)", "24495637" + "7656262"),
    ("Real Databricks Run ID (r4-finops)", "27928388" + "3193135"),
    ("Real Databricks Run ID (r4-orch)", "27421957" + "0115201"),
]

SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", ".ruff_cache", ".engines", ".databricks"}


def _iter_repo_files() -> list[Path]:
    if (REPO_ROOT / ".git").exists():
        proc = subprocess.run(
            ["git", "ls-files"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        return [REPO_ROOT / rel for rel in proc.stdout.splitlines() if (REPO_ROOT / rel).is_file()]
    files: list[Path] = []
    for p in REPO_ROOT.rglob("*"):
        if p.is_file() and not any(part in SKIP_DIRS for part in p.relative_to(REPO_ROOT).parts):
            files.append(p)
    return files


def test_no_private_workspace_ids_emails_or_local_paths_in_tracked_files():
    violations: list[str] = []
    for path in _iter_repo_files():
        rel = path.relative_to(REPO_ROOT).as_posix()
        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for label, needle in FORBIDDEN_PATTERNS:
            if needle in content:
                violations.append(f"{rel}: contém {label}")

    assert not violations, "Dados privados/ambiente encontrados em arquivos rastreados:\n" + "\n".join(violations)


def test_mit_license_declared_across_root_and_package_manifests():
    license_file = REPO_ROOT / "LICENSE"
    assert license_file.is_file(), "Arquivo LICENSE ausente na raiz do repositório"
    license_text = license_file.read_text(encoding="utf-8")
    assert "MIT License" in license_text
    assert "Permission is hereby granted, free of charge" in license_text

    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    proj_license = pyproject.get("project", {}).get("license")
    if isinstance(proj_license, dict):
        assert proj_license.get("text") == "MIT", f"pyproject.toml license inválida: {proj_license!r}"
    else:
        assert proj_license == "MIT", f"pyproject.toml deve declarar license MIT, obtido: {proj_license!r}"

    for rel in ("package.json", "apps/orders_bi_app/package.json", "apps/cockpit/package.json"):
        pkg_path = REPO_ROOT / rel
        assert pkg_path.is_file(), f"Manifesto ausente: {rel}"
        pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
        assert pkg.get("license") == "MIT", f'{rel} deve declarar "license": "MIT", obtido: {pkg.get("license")!r}'
