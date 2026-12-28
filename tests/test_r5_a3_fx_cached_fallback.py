"""Rodada 5 — A3 (TDD):
- `resources/orders_quality_job.job.yml` (task `ensure_fx_reference_tables`) passa `--allow-cached-fallback`,
  enquanto o job diário `resources/orders_fx_ptax_sync.job.yml` permanece estrito (sem fallback) para gerar alerta.
- Quando a API FX falha e `--allow-cached-fallback` está ativo:
  - se `bcb_ptax_daily_rates` já tem USD e MXN com idade <= 7 dias -> retorna 0 com aviso explícito (`degraded_fallback: true`);
  - se a tabela não existe, está vazia, falta uma das moedas ou alguma cotação tem > 7 dias -> retorna 1.
- Sem `--allow-cached-fallback` (job diário), falha da API sempre retorna 1 mesmo com cache recente.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import yaml

from databricks_factory.metrics import bcb_ptax_sync

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_a3_orchestrator_enables_cached_fallback_while_daily_fx_job_stays_strict() -> None:
    orch = yaml.safe_load((REPO_ROOT / "resources" / "orders_quality_job.job.yml").read_text(encoding="utf-8"))
    orch_tasks = orch["resources"]["jobs"]["orders_medallion_orchestrator"]["tasks"]
    fx_task = next(t for t in orch_tasks if t["task_key"] == "ensure_fx_reference_tables")
    orch_params = list(fx_task["spark_python_task"]["parameters"])
    assert "--allow-cached-fallback" in orch_params, (
        "Orquestrador deve passar --allow-cached-fallback em ensure_fx_reference_tables"
    )

    daily_path = REPO_ROOT / "resources" / "orders_fx_ptax_sync.job.yml"
    if daily_path.exists():
        daily = yaml.safe_load(daily_path.read_text(encoding="utf-8"))
        for job in (daily.get("resources", {}).get("jobs") or {}).values():
            for task in job.get("tasks") or []:
                params = list((task.get("spark_python_task") or {}).get("parameters") or [])
                assert "--allow-cached-fallback" not in params, (
                    "Job diário de câmbio NÃO deve usar --allow-cached-fallback (precisa falhar para alertar)"
                )


def test_a3_cached_fallback_succeeds_with_warning_when_fresh_rates_exist(monkeypatch, capsys) -> None:
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    def _boom(*args, **kwargs):
        raise RuntimeError("BCB PTAX API timeout simulado")

    monkeypatch.setattr(bcb_ptax_sync, "fetch_bcb_ptax_usd_history", _boom)
    monkeypatch.setattr(bcb_ptax_sync, "fetch_mxn_to_brl_history", _boom)

    cached_rows = [
        {"rate_date": yesterday, "country_code": "US", "currency_code": "USD", "rate_to_brl": 5.55, "source_name": "BCB_PTAX_OLINDA"},
        {"rate_date": yesterday, "country_code": "MX", "currency_code": "MXN", "rate_to_brl": 0.28, "source_name": "ECB_FRANKFURTER_CROSS_TO_BRL"},
    ]
    monkeypatch.setattr(bcb_ptax_sync, "_load_cached_fx_rows", lambda catalog: cached_rows)

    rc = bcb_ptax_sync.main(["--catalog", "main", "--mode", "dry-run", "--allow-cached-fallback"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0, out
    assert out["ok"] is True
    assert out.get("degraded_fallback") is True
    assert out.get("warning"), "Fallback degradado deve emitir aviso explícito"


def test_a3_cached_fallback_fails_when_cache_missing_stale_or_incomplete(monkeypatch, capsys) -> None:
    stale_day = (date.today() - timedelta(days=10)).isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    def _boom(*args, **kwargs):
        raise RuntimeError("FX API indisponível")

    monkeypatch.setattr(bcb_ptax_sync, "fetch_bcb_ptax_usd_history", _boom)
    monkeypatch.setattr(bcb_ptax_sync, "fetch_mxn_to_brl_history", _boom)

    # Caso 1: tabela inexistente/vazia
    monkeypatch.setattr(bcb_ptax_sync, "_load_cached_fx_rows", lambda catalog: [])
    assert bcb_ptax_sync.main(["--catalog", "main", "--mode", "dry-run", "--allow-cached-fallback"]) == 1
    capsys.readouterr()

    # Caso 2: cotação vencida (> 7 dias)
    monkeypatch.setattr(
        bcb_ptax_sync,
        "_load_cached_fx_rows",
        lambda catalog: [
            {"rate_date": stale_day, "country_code": "US", "currency_code": "USD", "rate_to_brl": 5.55, "source_name": "BCB_PTAX_OLINDA"},
            {"rate_date": yesterday, "country_code": "MX", "currency_code": "MXN", "rate_to_brl": 0.28, "source_name": "ECB_FRANKFURTER_CROSS_TO_BRL"},
        ],
    )
    assert bcb_ptax_sync.main(["--catalog", "main", "--mode", "dry-run", "--allow-cached-fallback"]) == 1
    capsys.readouterr()

    # Caso 3: falta MXN
    monkeypatch.setattr(
        bcb_ptax_sync,
        "_load_cached_fx_rows",
        lambda catalog: [
            {"rate_date": yesterday, "country_code": "US", "currency_code": "USD", "rate_to_brl": 5.55, "source_name": "BCB_PTAX_OLINDA"},
        ],
    )
    assert bcb_ptax_sync.main(["--catalog", "main", "--mode", "dry-run", "--allow-cached-fallback"]) == 1
    capsys.readouterr()


def test_a3_without_fallback_flag_api_failure_still_fails_even_with_fresh_cache(monkeypatch, capsys) -> None:
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    def _boom(*args, **kwargs):
        raise RuntimeError("FX API indisponível")

    monkeypatch.setattr(bcb_ptax_sync, "fetch_bcb_ptax_usd_history", _boom)
    monkeypatch.setattr(bcb_ptax_sync, "fetch_mxn_to_brl_history", _boom)
    monkeypatch.setattr(
        bcb_ptax_sync,
        "_load_cached_fx_rows",
        lambda catalog: [
            {"rate_date": yesterday, "country_code": "US", "currency_code": "USD", "rate_to_brl": 5.55, "source_name": "BCB_PTAX_OLINDA"},
            {"rate_date": yesterday, "country_code": "MX", "currency_code": "MXN", "rate_to_brl": 0.28, "source_name": "ECB_FRANKFURTER_CROSS_TO_BRL"},
        ],
    )

    rc = bcb_ptax_sync.main(["--catalog", "main", "--mode", "dry-run"])
    assert rc == 1
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False
