"""Vercel Python Serverless Function: Isolated Server Racks Excel (.xlsx + charts) & CSV export."""

from __future__ import annotations

import csv
import io
import json
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from openpyxl import Workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
RAW_RACKS_URL = "https://raw.githubusercontent.com/abdelrahamanashraf/leadpulse-studio/main/public/data/racks_leads.json"

COLUMNS = [
    ("business_name", "Company Name"),
    ("rack_tier", "Buyer Tier"),
    ("rack_segment", "Target Segment"),
    ("rack_score", "Rack Need Score"),
    ("recommended_rack", "Recommended Rack Spec"),
    ("rack_pitch", "Sales Pitch Angle"),
    ("crm_status", "CRM Status"),
    ("emails", "Email(s)"),
    ("email_verified", "Email Status"),
    ("phone", "Phone"),
    ("website", "Website"),
    ("category", "Google Category"),
    ("rating", "Rating"),
    ("review_count", "Reviews"),
    ("address", "Address"),
    ("maps_link", "Google Maps Link"),
    ("notes", "Notes"),
]


def load_racks() -> list[dict[str, Any]]:
    local = ROOT / "public" / "data" / "racks_leads.json"
    if local.exists():
        return json.loads(local.read_text(encoding="utf-8"))
    with urllib.request.urlopen(RAW_RACKS_URL, timeout=8) as r:
        return json.loads(r.read().decode("utf-8"))


def build_csv(rows: list[dict[str, Any]]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([lbl for _, lbl in COLUMNS])
    for r in rows:
        w.writerow([r.get(k, "") for k, _ in COLUMNS])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def build_excel(leads: list[dict[str, Any]]) -> bytes:
    wb = Workbook()
    t1 = [r for r in leads if "Tier 1" in (r.get("rack_tier") or "")]
    t2 = [r for r in leads if "Tier 2" in (r.get("rack_tier") or "")]
    em = [r for r in leads if r.get("emails_list")]

    def pop(ws, rows: list[dict[str, Any]], hx: str) -> None:
        fill = PatternFill("solid", fgColor=hx)
        font = Font(bold=True, color="FFFFFF", size=11)
        ws.append([lbl for _, lbl in COLUMNS])
        for c in range(1, len(COLUMNS) + 1):
            cell = ws.cell(row=1, column=c)
            cell.fill, cell.font, cell.alignment = fill, font, Alignment(vertical="center")
        ws.row_dimensions[1].height = 24
        for r in rows:
            ws.append([r.get(k, "") for k, _ in COLUMNS])
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{max(len(rows) + 1, 1)}"
        for c in range(1, len(COLUMNS) + 1):
            ws.column_dimensions[get_column_letter(c)].width = 24

    ws1 = wb.active
    ws1.title = "Tier 1 - Direct Buyers"
    pop(ws1, t1, "0F766E")
    pop(wb.create_sheet("Tier 2 - Enterprise"), t2, "1D4ED8")
    pop(wb.create_sheet("Has Email"), em, "4F46E5")
    pop(wb.create_sheet("All Rack Prospects"), leads, "334155")

    ws_d = wb.create_sheet("Dashboard")
    ws_d["A1"] = "Server Racks B2B Prospect Dashboard"
    ws_d["A1"].font = Font(bold=True, size=14)
    ws_d["A3"], ws_d["B3"] = "Updated (UTC)", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    ws_d["A4"], ws_d["B4"] = "Total Server Rack Prospects", len(leads)
    ws_d["A5"], ws_d["B5"] = "Tier 1 (Direct Buyers)", len(t1)
    ws_d["A6"], ws_d["B6"] = "Tier 2 (Enterprise)", len(t2)
    ws_d["A7"], ws_d["B7"] = "Has Email", len(em)

    ws_d["A10"], ws_d["B10"] = "Segment", "Companies"
    segs = Counter(r.get("rack_segment", "Other") for r in leads).most_common()
    for i, (sn, cnt) in enumerate(segs, start=11):
        ws_d.cell(row=i, column=1, value=sn)
        ws_d.cell(row=i, column=2, value=cnt)
    if segs:
        bar = BarChart()
        bar.title = "Server Rack Prospects by Segment"
        bar.add_data(Reference(ws_d, min_col=2, min_row=10, max_row=10 + len(segs)), titles_from_data=True)
        bar.set_categories(Reference(ws_d, min_col=1, min_row=11, max_row=10 + len(segs)))
        ws_d.add_chart(bar, "D3")

    t_start = 13 + len(segs)
    ws_d.cell(row=t_start, column=1, value="Buyer Tier")
    ws_d.cell(row=t_start, column=2, value="Count")
    tiers = Counter(r.get("rack_tier", "Other") for r in leads).most_common()
    for i, (tn, cnt) in enumerate(tiers, start=t_start + 1):
        ws_d.cell(row=i, column=1, value=tn)
        ws_d.cell(row=i, column=2, value=cnt)
    if tiers:
        pie = PieChart()
        pie.title = "Prospects by Buyer Tier"
        pie.add_data(Reference(ws_d, min_col=2, min_row=t_start, max_row=t_start + len(tiers)), titles_from_data=True)
        pie.set_categories(Reference(ws_d, min_col=1, min_row=t_start + 1, max_row=t_start + len(tiers)))
        ws_d.add_chart(pie, "D19")

    ws_d.column_dimensions["A"].width = 34
    ws_d.column_dimensions["B"].width = 16
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


class handler(BaseHTTPRequestHandler):
    def _send(self, data: bytes, ctype: str, filename: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        leads = load_racks()
        if path.endswith("/excel"):
            self._send(build_excel(leads), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "server_racks_leads.xlsx")
            return
        if "/csv/" in path:
            kind = path.rsplit("/", 1)[-1]
            if kind == "tier1":
                rows, fn = [r for r in leads if "Tier 1" in (r.get("rack_tier") or "")], "server_racks_tier1.csv"
            elif kind == "email":
                rows, fn = [r for r in leads if r.get("emails_list")], "server_racks_has_email.csv"
            else:
                rows, fn = leads, "server_racks_all.csv"
            self._send(build_csv(rows), "text/csv; charset=utf-8", fn)
            return
        self.send_response(404)
        self.end_headers()
