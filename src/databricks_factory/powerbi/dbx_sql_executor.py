"""P0.3 — Executor Databricks SQL resiliente para Windows (stdin/UTF-8), retomável e com proteção de truncamento."""

from __future__ import annotations

import hashlib
import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DEFAULT_AUTH_TIMEOUT_SEC = 60
DEFAULT_QUERY_TIMEOUT_SEC = 120
DEFAULT_MAX_ROWS = 50_000


@dataclass(frozen=True)
class DatabricksTargetConfig:
    profile: str
    host: str
    warehouse_id: str
    expected_host: str = ""
    allow_warehouse_start: bool = False
    auth_timeout_sec: int = DEFAULT_AUTH_TIMEOUT_SEC
    query_timeout_sec: int = DEFAULT_QUERY_TIMEOUT_SEC


@dataclass(frozen=True)
class BatchQuerySpec:
    query_id: str
    sql: str
    visual_ref: str = ""


def validate_target_config(target: DatabricksTargetConfig) -> dict[str, Any]:
    """Valida perfil, host e warehouse antes de enviar a primeira consulta."""
    errors: list[str] = []
    if not target.profile.strip():
        errors.append("profile ausente: informe um perfil explícito validado.")
    if not target.host.strip() or not target.host.strip().startswith("https://"):
        errors.append("host inválido ou ausente: esperado URL https://<workspace-host>.")
    if not target.warehouse_id.strip() or target.warehouse_id.strip().startswith("<"):
        errors.append("warehouse_id ausente ou placeholder: informe o ID real do SQL Warehouse.")
    if target.expected_host.strip():
        norm_host = target.host.strip().rstrip("/").lower()
        norm_exp = target.expected_host.strip().rstrip("/").lower()
        if norm_host != norm_exp:
            errors.append(f"Divergência de workspace host: configurado '{norm_host}' vs esperado '{norm_exp}'.")
    if target.auth_timeout_sec < 10:
        errors.append("auth_timeout_sec muito curto (< 10s).")
    if target.query_timeout_sec < 10:
        errors.append("query_timeout_sec muito curto (< 10s).")
    return {"ok": not errors, "errors": errors}


def sql_sha256(sql: str) -> str:
    return hashlib.sha256(sql.strip().encode("utf-8")).hexdigest()


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def default_subprocess_runner(
    cmd: list[str],
    *,
    input_text: str,
    timeout: int,
) -> subprocess.CompletedProcess[str]:
    """Executa CLI com UTF-8 estrito e payload via stdin (evita WinError 206 e UnicodeDecodeError CP1252)."""
    proc = subprocess.run(
        cmd,
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    return subprocess.CompletedProcess(
        args=proc.args,
        returncode=proc.returncode,
        stdout=proc.stdout or "",
        stderr=proc.stderr or "",
    )


class ResumableBatchExecutor:
    """Executa lotes SQL com máquina de estados, checkpoint atômico por consulta e trava > 50k linhas."""

    def __init__(
        self,
        *,
        target: DatabricksTargetConfig,
        work_dir: Path,
        runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
        max_rows: int = DEFAULT_MAX_ROWS,
    ) -> None:
        self.target = target
        self.work_dir = Path(work_dir)
        self.runner = runner or default_subprocess_runner
        self.max_rows = max_rows
        self.checkpoint_path = self.work_dir / "checkpoint.json"
        self.results_dir = self.work_dir / "results"

    def ensure_warehouse_running(self, *, current_state: str) -> dict[str, Any]:
        """Nunca inicia ou encerra warehouse compartilhado sem allow_warehouse_start=True."""
        state = current_state.strip().upper()
        if state == "RUNNING":
            return {"ok": True, "state": state, "started": False}
        if not self.target.allow_warehouse_start:
            raise PermissionError(
                f"SQL Warehouse está em estado '{state}'. Início automático bloqueado "
                "(defina allow_warehouse_start=True com autorização explícita)."
            )
        return {"ok": True, "state": state, "started": True}

    def _load_checkpoint(self) -> dict[str, Any]:
        if not self.checkpoint_path.is_file():
            return {"schema_version": "1.0", "queries": {}}
        return json.loads(self.checkpoint_path.read_text(encoding="utf-8"))

    def _save_checkpoint(self, state: dict[str, Any]) -> None:
        state["updated_at_utc"] = datetime.now(UTC).isoformat()
        _atomic_write_json(self.checkpoint_path, state)

    def run_batch(self, queries: list[BatchQuerySpec], *, resume: bool = False) -> dict[str, Any]:
        validation = validate_target_config(self.target)
        if not validation["ok"]:
            return {
                "ok": False,
                "error_code": "INVALID_TARGET_CONFIG",
                "errors": validation["errors"],
                "counts": {"pending": len(queries), "succeeded": 0, "failed": 0, "truncated": 0},
            }

        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.results_dir.mkdir(parents=True, exist_ok=True)
        state = self._load_checkpoint() if resume else {"schema_version": "1.0", "queries": {}}
        qmap: dict[str, dict[str, Any]] = state.setdefault("queries", {})

        for spec in queries:
            qhash = sql_sha256(spec.sql)
            prev = qmap.get(spec.query_id)
            result_file = self.results_dir / f"{spec.query_id}.json"

            # Retomada idempotente: pula apenas se já succeeded com o mesmo sql_sha256 e arquivo íntegro
            if (
                resume
                and isinstance(prev, dict)
                and prev.get("status") == "succeeded"
                and prev.get("sql_sha256") == qhash
                and result_file.is_file()
            ):
                continue

            qmap[spec.query_id] = {
                "query_id": spec.query_id,
                "visual_ref": spec.visual_ref,
                "sql_sha256": qhash,
                "status": "running",
                "started_at_utc": datetime.now(UTC).isoformat(),
            }
            self._save_checkpoint(state)

            payload_json = json.dumps(
                {
                    "warehouse_id": self.target.warehouse_id,
                    "statement": spec.sql,
                    "wait_timeout": f"{min(50, self.target.query_timeout_sec)}s",
                    "row_limit": self.max_rows,
                },
                ensure_ascii=False,
            )
            cmd = [
                "databricks",
                "api",
                "post",
                "/api/2.0/sql/statements",
                "--profile",
                self.target.profile,
                "--json",
                "@-",
            ]

            try:
                proc = self.runner(cmd, input_text=payload_json, timeout=self.target.query_timeout_sec)
            except subprocess.TimeoutExpired as exc:
                qmap[spec.query_id].update(
                    {
                        "status": "failed",
                        "error_category": "timeout",
                        "error": f"Timeout após {self.target.query_timeout_sec}s: {exc}",
                        "finished_at_utc": datetime.now(UTC).isoformat(),
                    }
                )
                self._save_checkpoint(state)
                continue
            except OSError as exc:
                qmap[spec.query_id].update(
                    {
                        "status": "failed",
                        "error_category": "os_error",
                        "error": str(exc),
                        "finished_at_utc": datetime.now(UTC).isoformat(),
                    }
                )
                self._save_checkpoint(state)
                continue

            stdout_txt = proc.stdout or ""
            stderr_txt = proc.stderr or ""
            if proc.returncode != 0 or not stdout_txt.strip():
                qmap[spec.query_id].update(
                    {
                        "status": "failed",
                        "error_category": "cli_error",
                        "returncode": proc.returncode,
                        "error": stderr_txt.strip() or f"CLI retornou código {proc.returncode} sem stdout.",
                        "finished_at_utc": datetime.now(UTC).isoformat(),
                    }
                )
                self._save_checkpoint(state)
                continue

            try:
                resp = json.loads(stdout_txt)
            except json.JSONDecodeError as exc:
                qmap[spec.query_id].update(
                    {
                        "status": "failed",
                        "error_category": "invalid_json",
                        "error": f"JSON inválido no retorno da API: {exc}",
                        "finished_at_utc": datetime.now(UTC).isoformat(),
                    }
                )
                self._save_checkpoint(state)
                continue

            stmt_state = str((resp.get("status") or {}).get("state") or "UNKNOWN")
            if stmt_state != "SUCCEEDED":
                qmap[spec.query_id].update(
                    {
                        "status": "failed",
                        "error_category": "query_error",
                        "statement_state": stmt_state,
                        "error": json.dumps(resp.get("status") or {}, ensure_ascii=False),
                        "finished_at_utc": datetime.now(UTC).isoformat(),
                    }
                )
                self._save_checkpoint(state)
                continue

            manifest = resp.get("manifest") or {}
            cols = [c.get("name", "") for c in (manifest.get("schema") or {}).get("columns", [])]
            rows = (resp.get("result") or {}).get("data_array") or []
            total_row_count = int(manifest.get("total_row_count") or len(rows))
            is_truncated = bool(manifest.get("truncated")) or len(rows) > self.max_rows or total_row_count > self.max_rows
            final_status = "truncated" if is_truncated else "succeeded"

            _atomic_write_json(
                result_file,
                {
                    "query_id": spec.query_id,
                    "visual_ref": spec.visual_ref,
                    "sql_sha256": qhash,
                    "status": final_status,
                    "columns": cols,
                    "rows_returned": len(rows),
                    "total_row_count": total_row_count,
                    "truncated": is_truncated,
                    "rows": rows,
                    "saved_at_utc": datetime.now(UTC).isoformat(),
                },
            )
            qmap[spec.query_id].update(
                {
                    "status": final_status,
                    "rows_returned": len(rows),
                    "total_row_count": total_row_count,
                    "truncated": is_truncated,
                    "result_file": result_file.name,
                    "finished_at_utc": datetime.now(UTC).isoformat(),
                }
            )
            self._save_checkpoint(state)

        counts = {"pending": 0, "running": 0, "succeeded": 0, "failed": 0, "truncated": 0}
        for spec in queries:
            st = str((qmap.get(spec.query_id) or {}).get("status") or "pending")
            counts[st] = counts.get(st, 0) + 1

        all_clean = counts["failed"] == 0 and counts["truncated"] == 0 and counts["succeeded"] == len(queries)
        return {
            "ok": all_clean,
            "checkpoint_path": str(self.checkpoint_path),
            "counts": counts,
            "queries": {spec.query_id: qmap.get(spec.query_id) for spec in queries},
        }
