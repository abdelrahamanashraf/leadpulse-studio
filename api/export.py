"""Vercel Python Serverless Function: On-the-fly Excel (.xlsx + charts), Visual HTML, and CSV exports."""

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
from urllib.parse import parse_qs, urlparse

from openpyxl import Workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
RAW_LEADS_URL = "https://raw.githubusercontent.com/abdelrahamanashraf/leadpulse-studio/main/public/data/leads.json"
RAW_VISUAL_URL = "https://raw.githubusercontent.com/abdelrahamanashraf/leadpulse-studio/main/docs/index.html"

COLUMNS = [
    ("business_name", "Business Name"),
    ("category_group", "Category Group"),
    ("crm_status", "CRM Status"),
    ("opportunity_score", "Opportunity Score"),
    ("pitch_angle", "Pitch Angle"),
    ("website_type", "Website Type"),
    ("website_audit_status", "Website Audit"),
    ("freshness_status", "Freshness (6m)"),
    ("emails", "Email(s)"),
    ("email_verified", "Email MX Status"),
    ("phone", "Phone"),
    ("website", "Website"),
    ("rating", "Rating"),
    ("review_count", "Reviews"),
    ("address", "Address"),
    ("maps_link", "Google Maps Link"),
]


def load_leads() -> list[dict[str, Any]]:
    local = ROOT / "public" / "data" / "leads.json"
    if local.exists():
        return json.loads(local.read_text(encoding="utf-8"))
    with urllib.request.urlopen(RAW_LEADS_URL, timeout=8) as r:
        return json.loads(r.read().decode("utf-8"))


def build_csv(rows: list[dict[str, Any]]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([lbl for _, lbl in COLUMNS])
    for rec in rows:
        w.writerow([rec.get(k, "") for k, _ in COLUMNS])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def style_sheet(ws, rows: list[dict[str, Any]], header_hex: str) -> None:
    fill = PatternFill("solid", fgColor=header_hex)
    font = Font(bold=True, color="FFFFFF", size=11)
    ws.append([lbl for _, lbl in COLUMNS])
    for c in range(1, len(COLUMNS) + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 24
    for r in rows:
        ws.append([r.get(k, "") for k, _ in COLUMNS])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{max(len(rows) + 1, 1)}"
    for c in range(1, len(COLUMNS) + 1):
        ws.column_dimensions[get_column_letter(c)].width = 24


def build_excel(leads: list[dict[str, Any]], months: int) -> bytes:
    new_6m = [r for r in leads if r.get("is_new_6m")]
    has_email = [r for r in leads if r.get("emails_list")]
    phone_only = [r for r in leads if not r.get("emails_list") and r.get("phone")]

    wb = Workbook()
    ws1 = wb.active
    ws1.title = f"New Last {months} Months"
    style_sheet(ws1, new_6m, "0F766E")
    style_sheet(wb.create_sheet("Has Email"), has_email, "1D4ED8")
    style_sheet(wb.create_sheet("Phone Only - No Website"), phone_only, "B45309")
    style_sheet(wb.create_sheet("All Businesses"), leads, "334155")

    ws_d = wb.create_sheet("Visual Dashboard")
    ws_d["A1"] = f"LeadPulse Visual Dashboard (Last {months} Months)"
    ws_d["A1"].font = Font(bold=True, size=14)
    ws_d["A3"] = "Generated (UTC)"
    ws_d["B3"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    ws_d["A4"] = "Total Unique Businesses"
    ws_d["B4"] = len(leads)
    ws_d["A5"] = f"New Last {months} Months"
    ws_d["B5"] = len(new_6m)
    ws_d["A6"] = "Has Email"
    ws_d["B6"] = len(has_email)

    ws_d["A9"] = "Category"
    ws_d["B9"] = "Total"
    ws_d["C9"] = "New"
    cats = Counter(r.get("category_group", "Other") for r in leads).most_common()
    new_cats = Counter(r.get("category_group", "Other") for r in new_6m)
    for i, (cname, cnt) in enumerate(cats, start=10):
        ws_d.cell(row=i, column=1, value=cname)
        ws_d.cell(row=i, column=2, value=cnt)
        ws_d.cell(row=i, column=3, value=new_cats.get(cname, 0))
    if cats:
        bar = BarChart()
        bar.title = "Businesses by Category"
        bar.add_data(Reference(ws_d, min_col=2, max_col=3, min_row=9, max_row=9 + len(cats)), titles_from_data=True)
        bar.set_categories(Reference(ws_d, min_col=1, min_row=10, max_row=9 + len(cats)))
        ws_d.add_chart(bar, "E3")

    seg_start = 12 + len(cats)
    ws_d.cell(row=seg_start, column=1, value="Website Audit")
    ws_d.cell(row=seg_start, column=2, value="Count")
    audits = Counter(r.get("website_audit_status", "Not Audited") for r in leads).most_common()
    for i, (st, cnt) in enumerate(audits, start=seg_start + 1):
        ws_d.cell(row=i, column=1, value=st)
        ws_d.cell(row=i, column=2, value=cnt)
    if audits:
        pie = PieChart()
        pie.title = "Website Audit Breakdown"
        pie.add_data(Reference(ws_d, min_col=2, min_row=seg_start, max_row=seg_start + len(audits)), titles_from_data=True)
        pie.set_categories(Reference(ws_d, min_col=1, min_row=seg_start + 1, max_row=seg_start + len(audits)))
        ws_d.add_chart(pie, "E19")

    ws_d.column_dimensions["A"].width = 30
    ws_d.column_dimensions["B"].width = 16
    ws_d.column_dimensions["C"].width = 16

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


class handler(BaseHTTPRequestHandler):
    def _send(self, data: bytes, ctype: str, filename: str | None = None) -> None:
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

        if path.endswith("/visual"):
            local = ROOT / "public" / "visual-report.html"
            data = local.read_bytes() if local.exists() else urllib.request.urlopen(RAW_VISUAL_URL, timeout=8).read()
            dl = (qs.get("download") or ["0"])[0] == "1"
            self._send(data, "text/html; charset=utf-8", "leads_visual_report.html" if dl else None)
            return

        leads = load_leads()
        if path.endswith("/excel"):
            self._send(
                build_excel(leads, months),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "leads.xlsx",
            )
            return

        if "/csv/" in path:
            kind = path.rsplit("/", 1)[-1]
            if kind == "new":
                rows, fn = [r for r in leads if r.get("is_new_6m")], f"new_last_{months}_months.csv"
            elif kind == "email":
                rows, fn = [r for r in leads if r.get("emails_list")], "has_email.csv"
            elif kind == "phone":
                rows, fn = [r for r in leads if not r.get("emails_list") and r.get("phone")], "phone_only_no_website.csv"
            else:
                rows, fn = leads, "all_leads.csv"
            self._send(build_csv(rows), "text/csv; charset=utf-8", fn)
            return

        self.send_response(404)
        self.end_headers()
