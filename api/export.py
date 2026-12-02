"""Vercel Python Serverless Function: On-the-fly Excel (.xlsx + charts), Visual HTML, and CSV exports."""

from __future__ import annotations

import json
import sys
import tempfile
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import export_visual_report  # noqa: E402
import process_leads  # noqa: E402


def _load_snapshot(months: int) -> list[dict]:
    data_file = ROOT / "public" / "data" / "leads.json"
    if not data_file.exists():
        return []
    leads = json.loads(data_file.read_text(encoding="utf-8"))
    merged, _, _ = process_leads.merge_leads(leads, [], lookback_months=months)
    return merged


class handler(BaseHTTPRequestHandler):
    def _send_bytes(self, data: bytes, ctype: str, filename: str | None = None) -> None:
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        months = max(1, min(24, int((qs.get("months") or ["6"])[0])))
        leads = _load_snapshot(months)
        new_6m, has_email, phone_only = process_leads.split_leads(leads)

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            if path.endswith("/excel"):
                out = tdir / "leads.xlsx"
                process_leads.write_excel(out, leads, new_6m, has_email, phone_only, months)
                self._send_bytes(
                    out.read_bytes(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "leads.xlsx",
                )
                return

            if path.endswith("/visual"):
                out = tdir / "leads_visual_report.html"
                export_visual_report.generate_visual_report(leads, out, lookback_months=months)
                download = (qs.get("download") or ["0"])[0] == "1"
                self._send_bytes(
                    out.read_bytes(),
                    "text/html; charset=utf-8",
                    "leads_visual_report.html" if download else None,
                )
                return

            if "/csv/" in path:
                kind = path.rsplit("/", 1)[-1]
                mapping = {
                    "new": (f"new_last_{months}_months.csv", new_6m),
                    "email": ("has_email.csv", has_email),
                    "phone": ("phone_only_no_website.csv", phone_only),
                    "all": ("all_leads.csv", leads),
                }
                fname, rows = mapping.get(kind, ("all_leads.csv", leads))
                out = tdir / fname
                process_leads.write_csv(out, rows)
                self._send_bytes(out.read_bytes(), "text/csv; charset=utf-8", fname)
                return

        self.send_response(404)
        self.end_headers()
