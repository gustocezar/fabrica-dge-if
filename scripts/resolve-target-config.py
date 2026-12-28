#!/usr/bin/env python3
"""Resolvedor e validador estrito de configuração por target (dev / hml / prod).

Garante:
  - catalog, schema, portal_state_volume e warehouse_id resolvidos por target;
  - NENHUM vazamento de `orders_medallion_dev` em hml ou prod;
  - NENHUM estado do Portal dentro de `raw_landing` (exclusivo do Auto Loader);
  - Falha imediata com mensagem clara se `warehouse_id` não for informado em hml/prod
    (nunca inventa IDs).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import yaml

EMAIL_FORMAT_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
FORBIDDEN_EXAMPLE_DOMAINS = ("example.com", "example.org", "example.net")
FORBIDDEN_EXAMPLE_TLDS = (".example", ".invalid", ".test", ".localhost")


def _is_forbidden_example_domain(domain: str) -> bool:
    d = domain.strip().lower().rstrip(".")
    if d == "localhost":
        return True
    if any(d == ex or d.endswith(f".{ex}") for ex in FORBIDDEN_EXAMPLE_DOMAINS):
        return True
    return any(d.endswith(tld) for tld in FORBIDDEN_EXAMPLE_TLDS)


def _resolve_vars(
    bundle_doc: dict[str, Any],
    target: str,
    cli_warehouse_id: str = "",
    cli_alert_email: str = "",
) -> dict[str, str]:
    targets = bundle_doc.get("targets") or {}
    if target not in targets:
        raise ValueError(f"Target '{target}' não existe em databricks.yml (disponíveis: {sorted(targets.keys())}).")

    resolved: dict[str, str] = {}
    for k, vdef in (bundle_doc.get("variables") or {}).items():
        if isinstance(vdef, dict) and vdef.get("default") not in (None, ""):
            resolved[k] = str(vdef["default"])
        else:
            resolved[k] = ""

    for k, v in (targets[target].get("variables") or {}).items():
        if v is not None:
            resolved[k] = str(v)

    if cli_warehouse_id:
        resolved["warehouse_id"] = cli_warehouse_id
    elif not resolved.get("warehouse_id") and os.environ.get("DATABRICKS_WAREHOUSE_ID"):
        resolved["warehouse_id"] = os.environ["DATABRICKS_WAREHOUSE_ID"]

    if cli_alert_email:
        resolved["alert_email"] = cli_alert_email
    elif not resolved.get("alert_email"):
        env_alert = os.environ.get("BUNDLE_VAR_alert_email") or os.environ.get("DATABRICKS_ALERT_EMAIL") or ""
        if env_alert:
            resolved["alert_email"] = env_alert

    return resolved


def resolve_target_config(
    repo_root: Path,
    target: str,
    warehouse_id: str = "",
    alert_email: str = "",
    render_dir: Path | None = None,
) -> dict[str, Any]:
    root_bundle = yaml.safe_load((repo_root / "databricks.yml").read_text(encoding="utf-8"))
    portal_bundle = yaml.safe_load((repo_root / "apps" / "factory_portal" / "databricks.yml").read_text(encoding="utf-8"))

    root_vars = _resolve_vars(root_bundle, target, cli_warehouse_id=warehouse_id, cli_alert_email=alert_email)
    portal_vars = _resolve_vars(portal_bundle, target, cli_warehouse_id=warehouse_id, cli_alert_email=alert_email)

    catalog = portal_vars.get("catalog") or root_vars.get("catalog")
    schema = portal_vars.get("schema") or root_vars.get("schema")
    portal_state_volume = portal_vars.get("portal_state_volume") or root_vars.get("portal_state_volume") or "portal_state"
    wh_id = portal_vars.get("warehouse_id") or root_vars.get("warehouse_id") or ""
    resolved_alert_email = (root_vars.get("alert_email") or portal_vars.get("alert_email") or "").strip()
    source_volume = root_vars.get("source_volume", "")

    if not catalog or not schema:
        raise ValueError(f"Target '{target}' sem catalog ou schema definido.")
    if not wh_id.strip():
        raise ValueError(
            f"warehouse_id obrigatório ausente para o target '{target}'. "
            f"Informe --warehouse-id <ID>, DATABRICKS_WAREHOUSE_ID=<ID> ou --var warehouse_id=<ID> (não invente IDs)."
        )
    if target in ("hml", "prod"):
        if not resolved_alert_email or not EMAIL_FORMAT_RE.fullmatch(resolved_alert_email):
            raise ValueError(
                f"alert_email obrigatório ausente ou inválido para o target '{target}'. "
                f"Informe --alert-email <email>, BUNDLE_VAR_alert_email=<email> ou --var alert_email=<email> no deploy."
            )
        domain = resolved_alert_email.rsplit("@", 1)[-1].lower()
        if _is_forbidden_example_domain(domain):
            raise ValueError(
                f"alert_email '{resolved_alert_email}' usa domínio proibido '{domain}' (RFC 2606/exemplo) no target '{target}'. "
                f"Configure um destinatário real via variável/secret de deploy."
            )
    elif resolved_alert_email and not EMAIL_FORMAT_RE.fullmatch(resolved_alert_email):
        raise ValueError(f"alert_email inválido para o target '{target}': '{resolved_alert_email}'.")
    if "raw_landing" in portal_state_volume:
        raise ValueError(
            f"portal_state_volume ('{portal_state_volume}') não pode apontar para raw_landing (reservado ao Auto Loader)."
        )
    if target != "dev" and "orders_medallion_dev" in f"{catalog}.{schema}.{source_volume}":
        raise ValueError(
            f"Vazamento de endereço de dev ('orders_medallion_dev') detectado na resolução do target '{target}'."
        )

    metric_view_source = f"{catalog}.{schema}.orders_executive_metrics"
    portal_state_dir = f"/Volumes/{catalog}/{schema}/{portal_state_volume}"
    portal_state_securable = f"{catalog}.{schema}.{portal_state_volume}"

    rendered_paths: list[str] = []
    if render_dir is not None:
        render_dir.mkdir(parents=True, exist_ok=True)

        # 1. Metric View SQL
        mv_rel = Path("src/databricks_factory/metrics/orders_executive.metric_view.sql")
        mv_src = (repo_root / mv_rel).read_text(encoding="utf-8")
        mv_out = mv_src.replace("${catalog}", catalog).replace("${schema}", schema)
        mv_dst = render_dir / mv_rel
        mv_dst.parent.mkdir(parents=True, exist_ok=True)
        mv_dst.write_text(mv_out, encoding="utf-8")
        rendered_paths.append(mv_rel.as_posix())

        # 2. Apps definitions.json
        for def_rel in (
            Path("apps/orders_bi_app/config/metric-views/definitions.json"),
            Path("apps/factory_portal/config/metric-views/definitions.json"),
        ):
            src_f = repo_root / def_rel
            if src_f.exists():
                defs = json.loads(src_f.read_text(encoding="utf-8"))
                if "metricViews" in defs and "orders_executive" in defs["metricViews"]:
                    defs["metricViews"]["orders_executive"]["source"] = metric_view_source
                dst_f = render_dir / def_rel
                dst_f.parent.mkdir(parents=True, exist_ok=True)
                dst_f.write_text(json.dumps(defs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                rendered_paths.append(def_rel.as_posix())

        # 3. Ontology files (substitui FQN de dev pelo FQN do target)
        dev_prefix = "main.orders_medallion_dev."
        target_prefix = f"{catalog}.{schema}."
        for onto_name in ("orders_ontology.yaml", "orders_ontology.jsonld", "genie_space_bundle.json"):
            src_o = repo_root / "ontology" / onto_name
            if src_o.exists():
                txt = src_o.read_text(encoding="utf-8").replace(dev_prefix, target_prefix)
                dst_o = render_dir / "ontology" / onto_name
                dst_o.parent.mkdir(parents=True, exist_ok=True)
                dst_o.write_text(txt, encoding="utf-8")
                rendered_paths.append(f"ontology/{onto_name}")

    return {
        "ok": True,
        "target": target,
        "catalog": catalog,
        "schema": schema,
        "warehouse_id": wh_id,
        "alert_email": resolved_alert_email,
        "source_volume": source_volume,
        "portal_state_volume": portal_state_volume,
        "portal_state_dir": portal_state_dir,
        "portal_state_securable": portal_state_securable,
        "metric_view_source": metric_view_source,
        "rendered_files": rendered_paths,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve e valida configuração DABs/Portal/Ontology por target (dev/hml/prod)")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--target", required=True, choices=["dev", "hml", "prod"])
    parser.add_argument("--warehouse-id", default="")
    parser.add_argument("--alert-email", default="")
    parser.add_argument("--render-dir", default="")
    args = parser.parse_args()
    try:
        out = resolve_target_config(
            Path(args.repo_root).resolve(),
            target=args.target,
            warehouse_id=args.warehouse_id,
            alert_email=args.alert_email,
            render_dir=Path(args.render_dir) if args.render_dir else None,
        )
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
