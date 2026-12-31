"""Loopback UTF-8 HTTP Preview Server, Revision Index by Hash & Anti-Mojibake Guard (P2.4).

Solves local Windows preview and revision governance issues:
  - Anti-mojibake validator detecting CP1252/Latin-1 corruption (`Ã§`, `Ã£`, `Ã³`, `Â`, `\\ufffd`).
  - Hash-traceable HTML revision index (`source_sha256`, `generated_at`, `framework_version`,
    `homologation_state`) using relative HTTP links (zero `file://` URLs).
  - Explicit loopback (`127.0.0.1`) HTTP preview server serving UTF-8 headers with HTTP 200
    readiness verification before returning.
"""

from __future__ import annotations

import html
import re
import threading
import urllib.request
from dataclasses import dataclass
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

MOJIBAKE_PATTERNS = (
    ("UTF8_AS_LATIN1_CEDILLA", re.compile(r"Ã§|Ã‡")),
    ("UTF8_AS_LATIN1_ACCENT", re.compile(r"Ã[¡£¢©ª³µº¡-¿]")),
    ("UTF8_AS_LATIN1_NBSP_ARTIFACT", re.compile(r"Â[—–\s\u00a0]")),
    ("REPLACEMENT_CHAR", re.compile(r"\ufffd")),
)


@dataclass
class RevisionEntry:
    title: str
    relative_href: str
    source_file: str
    source_sha256: str
    generated_at: str
    framework_version: str
    has_consulted_data: bool = False
    homologation_state: str = "TRANSLATED"


def validate_utf8_no_mojibake(target: str | Path) -> dict[str, Any]:
    """Validate that a file or directory contains clean UTF-8 without CP1252 mojibake."""
    path = Path(target)
    files = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in {".html", ".md", ".json", ".txt", ".js", ".css", ".tsx"})
    issues: list[dict[str, Any]] = []

    for fpath in files:
        try:
            text = fpath.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            issues.append({"file": str(fpath), "line": 0, "reason": f"Invalid UTF-8 decoding error: {exc}"})
            continue

        for line_no, line in enumerate(text.splitlines(), start=1):
            for label, regex in MOJIBAKE_PATTERNS:
                m = regex.search(line)
                if m:
                    issues.append(
                        {
                            "file": str(fpath),
                            "line": line_no,
                            "reason": f"Mojibake detected ({label}): token '{m.group(0)}'",
                            "snippet": line.strip()[:120],
                        }
                    )
                    break

    return {"ok": len(issues) == 0, "checked_files": len(files), "issues": issues}


def build_revision_index_html(entries: list[RevisionEntry], output_dir: str | Path) -> Path:
    """Write a UTF-8 revision index HTML with hash/date/version provenance and zero `file://` links."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows_html: list[str] = []
    for e in entries:
        href = e.relative_href.strip()
        if href.lower().startswith("file://"):
            raise ValueError(f"file:// links are forbidden in revision index: {href}")
        short_hash = e.source_sha256[:12]
        data_badge = "Consultado" if e.has_consulted_data else "Sem dados consultados"
        rows_html.append(
            "<tr>"
            f'<td><a href="{html.escape(href)}">{html.escape(e.title)}</a></td>'
            f"<td><code>{html.escape(e.source_file)}</code></td>"
            f"<td><code>{html.escape(short_hash)}</code></td>"
            f"<td>{html.escape(e.generated_at)}</td>"
            f"<td><code>{html.escape(e.framework_version)}</code></td>"
            f"<td>{html.escape(data_badge)}</td>"
            f"<td><strong>{html.escape(e.homologation_state)}</strong></td>"
            "</tr>"
        )

    doc = f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <title>Índice de Revisões Power BI — Pré-visualização Local HTTP</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 24px; color: #111827; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #d1d5db; padding: 8px 10px; text-align: left; }}
    th {{ background: #f3f4f6; }}
  </style>
</head>
<body>
  <h1>Índice de Revisões Rastreáveis (HTTP Local UTF-8)</h1>
  <table>
    <thead>
      <tr>
        <th>Relatório</th>
        <th>Artefato de Origem</th>
        <th>SHA-256 (12)</th>
        <th>Gerado em</th>
        <th>Framework</th>
        <th>Dados</th>
        <th>Homologação</th>
      </tr>
    </thead>
    <tbody>
      {"".join(rows_html)}
    </tbody>
  </table>
</body>
</html>
"""
    index_path = out_dir / "index.html"
    index_path.write_text(doc, encoding="utf-8")
    return index_path


class _Utf8PreviewHandler(SimpleHTTPRequestHandler):
    def guess_type(self, path: str) -> str:
        base = super().guess_type(path)
        if (base.startswith("text/") or base in ("application/json", "application/javascript")) and "charset=" not in base.lower():
            return f"{base}; charset=utf-8"
        return base

    def log_message(self, format: str, *args: Any) -> None:
        return


def start_local_preview_server(
    directory: str | Path,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
) -> tuple[ThreadingHTTPServer, str]:
    """Start a local HTTP preview server bound strictly to 127.0.0.1 and verify HTTP 200 readiness."""
    if host not in ("127.0.0.1", "localhost"):
        raise ValueError(f"Preview server must bind to loopback 127.0.0.1 only (got '{host}').")

    root = Path(directory).resolve()
    if not root.exists():
        raise FileNotFoundError(f"Preview directory does not exist: {root}")

    handler = partial(_Utf8PreviewHandler, directory=str(root))
    server = ThreadingHTTPServer((host, port), handler)
    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    url = f"http://{host}:{actual_port}/"
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            if resp.status != 200:
                raise RuntimeError(f"Preview server readiness check failed with HTTP {resp.status}")
    except Exception:
        server.shutdown()
        server.server_close()
        raise

    return server, url
