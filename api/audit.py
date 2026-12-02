"""Vercel Python Serverless Function: Live Website Audit + Deep Contact Crawler + MX Check."""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import audit_websites  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def _send_json(self, obj: dict, status: int = 200) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.end_headers()

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0") or 0)
        body_raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            body = json.loads(body_raw.decode("utf-8"))
        except json.JSONDecodeError:
            body = {}

        leads = body.get("leads")
        if not isinstance(leads, list):
            data_file = ROOT / "public" / "data" / "leads.json"
            leads = json.loads(data_file.read_text(encoding="utf-8")) if data_file.exists() else []

        # Cap per-invocation batch to fit cleanly within serverless timeout
        batch = leads[:20]
        audited = audit_websites.audit_leads_batch(batch, max_workers=8)
        self._send_json({"ok": True, "audited": len(audited), "leads": audited})
