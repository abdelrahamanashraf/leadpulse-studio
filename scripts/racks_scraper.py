#!/usr/bin/env python3
"""Isolated B2B lead collector & scorer for companies that need Server Racks
or have strong potential need for Server Racks / Network Cabinets (6U-42U).

Strictly isolated from the main LeadPulse dataset:
  - Raw files:   data/raw_racks/
  - Master DB:   data/racks_leads.json
  - Vercel sync: public/data/racks_leads.json
  - Exports:     output/racks/racks_leads.xlsx, racks_all.csv, racks_has_email.csv, racks_phone_only.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BASE_DIR = Path(__file__).resolve().parent.parent
BIN_PATH = BASE_DIR / "bin" / "google-maps-scraper"
RAW_RACKS_DIR = BASE_DIR / "data" / "raw_racks"
RACKS_MASTER = BASE_DIR / "data" / "racks_leads.json"
RACKS_PUBLIC = BASE_DIR / "public" / "data" / "racks_leads.json"
RACKS_OUTPUT = BASE_DIR / "output" / "racks"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_websites  # noqa: E402
import osm_scraper  # noqa: E402
import process_leads  # noqa: E402

RACK_SEGMENTS: list[dict[str, Any]] = [
    {
        "id": "integrators",
        "name": "IT & System Integrators",
        "tier": "Tier 1 · Direct Buyer",
        "base_score": 95,
        "recommended_rack": "18U–42U Server Cabinets + Bulk Wall-Mount 6U–12U",
        "keywords": ("system integrator", "network", "infrastructure", "it solution", "it company", "it services", "structured cabling", "server", "شبكات", "سيرفر", "تكنولوجيا المعلومات", "نظم معلومات"),
        "terms_en": ["IT infrastructure company", "network solutions company", "system integrator IT"],
        "terms_ar": ["شركة شبكات وسيرفرات", "شركة انظمة شبكات وتكنولوجيا المعلومات"],
    },
    {
        "id": "cctv_lowcurrent",
        "name": "CCTV & Low-Current Contractors",
        "tier": "Tier 1 · Direct Buyer",
        "base_score": 94,
        "recommended_rack": "6U–15U Wall-Mount NVR Cabinets + 27U–42U Racks",
        "keywords": ("cctv", "security system", "surveillance", "low current", "access control", "fire alarm", "smart home", "كاميرات مراقبة", "انظمة امنية", "تيار خفيف"),
        "terms_en": ["CCTV security systems company", "low current systems contractor"],
        "terms_ar": ["شركة كاميرات مراقبة وانظمة امنية", "شركة تيار خفيف"],
    },
    {
        "id": "datacenter_telecom",
        "name": "Data Centers, ISPs & Telecom",
        "tier": "Tier 1 · Direct Buyer",
        "base_score": 98,
        "recommended_rack": "42U–47U Heavy-Duty Server Racks (800x1000 / 800x1200) + PDUs",
        "keywords": ("data center", "datacenter", "colocation", "hosting", "cloud", "telecom", "isp", "voip", "fiber", "مركز بيانات", "اتصالات", "استضافة"),
        "terms_en": ["data center company", "telecom solutions company", "cloud hosting provider"],
        "terms_ar": ["مركز بيانات", "شركة اتصالات وانترنت"],
    },
    {
        "id": "hospitals_labs",
        "name": "Hospitals & Diagnostic Centers",
        "tier": "Tier 2 · Enterprise",
        "base_score": 84,
        "recommended_rack": "42U Server Room Rack (HIS/PACS) + 9U–12U Floor Switch Racks",
        "keywords": ("hospital", "medical center", "radiology", "diagnostic", "laboratory", "مستشفى", "مركز اشعة", "معمل تحاليل", "مركز طبي"),
        "terms_en": ["private hospital", "radiology and diagnostic center"],
        "terms_ar": ["مستشفى خاص", "مركز اشعة وتحاليل"],
    },
    {
        "id": "factories_logistics",
        "name": "Factories, Industrial & Logistics",
        "tier": "Tier 2 · Enterprise",
        "base_score": 82,
        "recommended_rack": "27U–42U Dust-Protected Server Rack + Warehouse 9U–12U Wall Racks",
        "keywords": ("factory", "manufacturing", "industrial", "construction", "logistics", "warehouse", "supply chain", "freight", "pharmaceutical", "electric utility", "مصنع", "صناعية", "مقاولات", "لوجستيات", "شحن"),
        "terms_en": ["manufacturing company", "logistics and warehouse company"],
        "terms_ar": ["مصنع صناعي", "شركة شحن ولوجستيات"],
    },
    {
        "id": "hotels_education",
        "name": "Hotels, Universities & Schools",
        "tier": "Tier 2 · Enterprise",
        "base_score": 78,
        "recommended_rack": "42U Main Core Rack + Floor Network Cabinets (IPTV/Wi-Fi/Labs)",
        "keywords": ("hotel", "resort", "university", "international school", "academy", "college", "فندق", "منتجع", "جامعة", "مدرسة دولية"),
        "terms_en": ["business hotel", "international school"],
        "terms_ar": ["فندق", "مدرسة دولية"],
    },
    {
        "id": "software_corporate",
        "name": "Software Houses & Corporate HQs",
        "tier": "Tier 3 · SMB Potential",
        "base_score": 74,
        "recommended_rack": "12U–27U Quiet Office Server Cabinet + Patch Panels",
        "keywords": ("software", "tech", "engineering", "consultancy", "holding", "group", "bank", "fintech", "call center", "bpo", "برمجيات", "هندسية", "كول سنتر"),
        "terms_en": ["software development company", "engineering consultancy company"],
        "terms_ar": ["شركة برمجيات", "مكتب استشارات هندسية"],
    },
]

RACK_EXPORT_COLUMNS = [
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
    ("source", "Source"),
    ("query", "Source Query"),
    ("maps_link", "Google Maps Link"),
    ("notes", "Notes"),
]


EXCLUDED_RETAIL_CATEGORIES = {
    "camera store",
    "photo shop",
    "photography studio",
    "mobile phone shop",
    "cell phone store",
    "hostel",
    "bed & breakfast",
    "guest house",
    "motel",
    "cafe",
    "coffee shop",
    "restaurant",
    "grocery store",
}

AGGREGATOR_EMAIL_DOMAINS = {
    "cairostayfinder.com",
    "booking.com",
    "expedia.com",
    "tripadvisor.com",
    "agoda.com",
    "yellowpages.com.eg",
    "yellowpages.com",
}


def is_valid_rack_prospect(rec: dict[str, Any]) -> bool:
    """Keep only reachable B2B prospects (must have phone or email, and not pure retail/hostel noise)."""
    gcat = (rec.get("category") or "").strip().lower()
    if gcat in EXCLUDED_RETAIL_CATEGORIES:
        return False
    has_phone = bool((rec.get("phone") or "").strip())
    has_email = bool(rec.get("emails_list"))
    return has_phone or has_email


def clean_rack_emails(emails: list[str]) -> list[str]:
    cleaned = []
    for em in emails:
        dom = em.split("@", 1)[1].lower() if "@" in em else ""
        if dom and dom not in AGGREGATOR_EMAIL_DOMAINS:
            cleaned.append(em)
    return cleaned


def classify_rack_prospect(rec: dict[str, Any]) -> dict[str, Any]:
    """Assign rack segment, buyer tier, 0-100 need score, recommended rack spec, and B2B pitch."""
    # Match on actual business name + Google category FIRST so query keywords don't misclassify
    primary_blob = " ".join(str(rec.get(k) or "") for k in ("business_name", "category")).lower()
    fallback_blob = str(rec.get("query") or "").lower()

    matched = None
    # Explicit priority: construction / industrial companies go to Enterprise (Tier 2), not IT Integrators
    if any(k in primary_blob for k in ("construction", "factory", "manufacturer", "industrial", "sugar", "oil", "pipe", "utility")):
        matched = next(s for s in RACK_SEGMENTS if s["id"] == "factories_logistics")

    if matched is None:
        for seg in RACK_SEGMENTS:
            if any(kw in primary_blob for kw in seg["keywords"]):
                matched = seg
                break

    if matched is None:
        for seg in RACK_SEGMENTS:
            if any(kw in fallback_blob for kw in seg["keywords"]):
                matched = seg
                break

    if matched is None:
        matched = RACK_SEGMENTS[-1]  # Software & Corporate default

    score = int(matched["base_score"])
    reviews = rec.get("review_count", 0)
    reviews = reviews if isinstance(reviews, int) else 0
    if reviews >= 50:
        score += 4
    if rec.get("emails_list"):
        score += 2
    if rec.get("phone"):
        score += 2
    score = max(40, min(100, score))

    seg_name = matched["name"]
    tier = matched["tier"]
    spec = matched["recommended_rack"]

    if matched["id"] == "integrators":
        pitch = "Repeat B2B reseller/integrator — pitch wholesale pricing & fast local stock on 6U–42U server & network cabinets"
    elif matched["id"] == "cctv_lowcurrent":
        pitch = "Active CCTV/low-current installer — recurring buyer for 6U–15U wall-mount NVR racks, patch panels & PDUs"
    elif matched["id"] == "datacenter_telecom":
        pitch = "High-density infrastructure operator — pitch heavy-duty 42U–47U server cabinets (800×1000/1200) & cooling/PDU accessories"
    elif matched["id"] == "hospitals_labs":
        pitch = "Multi-department medical facility — needs 42U core server rack (HIS/PACS) + floor network cabinets"
    elif matched["id"] == "factories_logistics":
        pitch = "Industrial/warehouse operation — needs rugged/dust-protected 27U–42U ERP/CCTV server racks & switch cabinets"
    elif matched["id"] == "hotels_education":
        pitch = "Multi-floor campus/property — needs core 42U server cabinet + floor-level switch & IPTV/Wi-Fi racks"
    else:
        pitch = "Growing corporate/tech office — strong candidate for a clean 12U–27U office server & structured cabling cabinet"

    rec["rack_segment"] = seg_name
    rec["rack_segment_id"] = matched["id"]
    rec["rack_tier"] = tier
    rec["rack_score"] = score
    rec["recommended_rack"] = spec
    rec["rack_pitch"] = pitch
    rec.setdefault("crm_status", "New")
    rec.setdefault("notes", "")
    rec.setdefault("follow_up_date", "")
    rec.setdefault("source", "Google Maps")
    return rec


def load_racks_master() -> list[dict[str, Any]]:
    if not RACKS_MASTER.exists():
        return []
    try:
        data = json.loads(RACKS_MASTER.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def merge_racks(
    existing: list[dict[str, Any]], incoming: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], int, int]:
    """Deduplicate strictly within the isolated Server Racks dataset."""
    merged: list[dict[str, Any]] = []
    key_to_idx: dict[str, int] = {}

    def register(r: dict[str, Any]) -> None:
        idx = len(merged)
        merged.append(r)
        for k in process_leads.compute_keys(r):
            key_to_idx.setdefault(k, idx)

    for r in existing:
        r["emails_list"] = clean_rack_emails(
            process_leads.extract_clean_emails(
                r.get("emails_list") if "emails_list" in r else r.get("emails")
            )
        )
        r["emails"] = ", ".join(r["emails_list"])
        r["phone_norm"] = process_leads.normalize_phone(r.get("phone"))
        if not is_valid_rack_prospect(r):
            continue
        classify_rack_prospect(r)
        register(r)

    added = 0
    updated = 0
    for r in incoming:
        if not r.get("business_name"):
            continue
        r["emails_list"] = clean_rack_emails(
            process_leads.extract_clean_emails(
                r.get("emails_list") if "emails_list" in r else r.get("emails")
            )
        )
        r["emails"] = ", ".join(r["emails_list"])
        r["phone_norm"] = process_leads.normalize_phone(r.get("phone"))
        if not is_valid_rack_prospect(r):
            continue
        classify_rack_prospect(r)

        match_idx = None
        for k in process_leads.compute_keys(r):
            if k in key_to_idx:
                match_idx = key_to_idx[k]
                break
        if match_idx is None:
            register(r)
            added += 1
        else:
            cur = merged[match_idx]
            changed = False
            for em in r.get("emails_list", []):
                if em not in cur["emails_list"]:
                    cur["emails_list"].append(em)
                    changed = True
            cur["emails"] = ", ".join(cur["emails_list"])
            for field in ("phone", "website", "address", "maps_link", "place_id", "latitude", "longitude"):
                if not cur.get(field) and r.get(field):
                    cur[field] = r[field]
                    changed = True
            cur["phone_norm"] = process_leads.normalize_phone(cur.get("phone"))
            classify_rack_prospect(cur)
            for k in process_leads.compute_keys(cur):
                key_to_idx.setdefault(k, match_idx)
            if changed:
                updated += 1

    merged.sort(
        key=lambda x: (
            -int(x.get("rack_score", 0)),
            0 if x.get("emails_list") else 1,
            -(x["review_count"] if isinstance(x.get("review_count"), int) else -1),
            x.get("business_name", "").lower(),
        )
    )
    return merged, added, updated


def write_racks_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow([lbl for _, lbl in RACK_EXPORT_COLUMNS])
        for r in rows:
            w.writerow([r.get(k, "") for k, _ in RACK_EXPORT_COLUMNS])


def write_racks_excel(path: Path, leads: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()

    tier1 = [r for r in leads if "Tier 1" in (r.get("rack_tier") or "")]
    tier2 = [r for r in leads if "Tier 2" in (r.get("rack_tier") or "")]
    has_email = [r for r in leads if r.get("emails_list")]

    def populate(ws, rows: list[dict[str, Any]], color: str) -> None:
        fill = PatternFill("solid", fgColor=color)
        font = Font(bold=True, color="FFFFFF", size=11)
        ws.append([lbl for _, lbl in RACK_EXPORT_COLUMNS])
        for c in range(1, len(RACK_EXPORT_COLUMNS) + 1):
            cell = ws.cell(row=1, column=c)
            cell.fill = fill
            cell.font = font
            cell.alignment = Alignment(vertical="center")
        ws.row_dimensions[1].height = 24
        for r in rows:
            ws.append([r.get(k, "") for k, _ in RACK_EXPORT_COLUMNS])
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(RACK_EXPORT_COLUMNS))}{max(len(rows) + 1, 1)}"
        for c in range(1, len(RACK_EXPORT_COLUMNS) + 1):
            ws.column_dimensions[get_column_letter(c)].width = 24

    ws_t1 = wb.active
    ws_t1.title = "Tier 1 - Direct Buyers"
    populate(ws_t1, tier1, "0F766E")
    populate(wb.create_sheet("Tier 2 - Enterprise"), tier2, "1D4ED8")
    populate(wb.create_sheet("Has Email"), has_email, "4F46E5")
    populate(wb.create_sheet("All Rack Prospects"), leads, "334155")

    ws_d = wb.create_sheet("Dashboard")
    ws_d["A1"] = "Server Racks B2B Prospect Dashboard"
    ws_d["A1"].font = Font(bold=True, size=14)
    ws_d["A3"], ws_d["B3"] = "Updated (UTC)", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    ws_d["A4"], ws_d["B4"] = "Total Server Rack Prospects", len(leads)
    ws_d["A5"], ws_d["B5"] = "Tier 1 (Direct Buyers / Integrators)", len(tier1)
    ws_d["A6"], ws_d["B6"] = "Tier 2 (Enterprise End-Users)", len(tier2)
    ws_d["A7"], ws_d["B7"] = "Has Email", len(has_email)

    ws_d["A10"], ws_d["B10"] = "Target Segment", "Companies"
    segs = Counter(r.get("rack_segment", "Other") for r in leads).most_common()
    for i, (sname, cnt) in enumerate(segs, start=11):
        ws_d.cell(row=i, column=1, value=sname)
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
    wb.save(path)


def export_racks_all(leads: list[dict[str, Any]]) -> dict[str, int]:
    RACKS_MASTER.parent.mkdir(parents=True, exist_ok=True)
    RACKS_PUBLIC.parent.mkdir(parents=True, exist_ok=True)
    RACKS_OUTPUT.mkdir(parents=True, exist_ok=True)

    RACKS_MASTER.write_text(json.dumps(leads, indent=2, ensure_ascii=False), encoding="utf-8")
    RACKS_PUBLIC.write_text(json.dumps(leads, ensure_ascii=False), encoding="utf-8")

    has_email = [r for r in leads if r.get("emails_list")]
    phone_only = [r for r in leads if not r.get("emails_list") and r.get("phone")]
    write_racks_csv(RACKS_OUTPUT / "racks_all.csv", leads)
    write_racks_csv(RACKS_OUTPUT / "racks_has_email.csv", has_email)
    write_racks_csv(RACKS_OUTPUT / "racks_phone_only.csv", phone_only)
    write_racks_excel(RACKS_OUTPUT / "racks_leads.xlsx", leads)

    return {
        "total": len(leads),
        "tier1": sum(1 for r in leads if "Tier 1" in (r.get("rack_tier") or "")),
        "tier2": sum(1 for r in leads if "Tier 2" in (r.get("rack_tier") or "")),
        "tier3": sum(1 for r in leads if "Tier 3" in (r.get("rack_tier") or "")),
        "has_email": len(has_email),
        "phone_ready": sum(1 for r in leads if r.get("phone")),
    }


def scrape_gmaps_queries(
    queries: list[tuple[str, str]],
    depth: int = 1,
    extract_emails: bool = True,
    run_audit: bool = True,
) -> dict[str, Any]:
    RAW_RACKS_DIR.mkdir(parents=True, exist_ok=True)
    incoming: list[dict[str, Any]] = []

    for query, lang in queries:
        ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", query.lower()).strip("_")[:50] or "rack_query"
        out_path = RAW_RACKS_DIR / f"{ts}__{slug}.jsonl"

        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as tf:
            tf.write(query + "\n")
            input_path = Path(tf.name)

        cmd = [
            str(BIN_PATH),
            "-input", str(input_path),
            "-results", str(out_path),
            "-json",
            "-depth", str(depth),
            "-c", "2",
            "-lang", lang,
            "-exit-on-inactivity", "45s",
        ]
        if extract_emails:
            cmd.append("-email")

        print(f"[Racks] Scraping ({lang.upper()}): {query}", flush=True)
        try:
            subprocess.run(cmd, cwd=str(BASE_DIR), timeout=180, check=False)
        except subprocess.TimeoutExpired:
            print(f"[Racks] Timeout reached for {query}, ingesting partial results.", flush=True)
        finally:
            input_path.unlink(missing_ok=True)

        if out_path.exists() and out_path.stat().st_size > 0:
            rows = process_leads.load_raw_file(out_path, default_query=query)
            for r in rows:
                r["source"] = "Google Maps"
                classify_rack_prospect(r)
            incoming.extend(rows)
            print(f"[Racks] -> collected {len(rows)} companies for {query}", flush=True)

    existing = load_racks_master()
    merged, added, updated = merge_racks(existing, incoming)

    if run_audit and merged:
        to_audit = [r for r in merged if r.get("website") and not r.get("email_verified")]
        if to_audit:
            audit_websites.audit_leads_batch(to_audit[:60], max_workers=8)
            for r in merged:
                classify_rack_prospect(r)

    stats = export_racks_all(merged)
    stats["added"] = added
    stats["updated"] = updated
    stats["scraped_raw"] = len(incoming)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect isolated B2B Server Rack prospects.")
    parser.add_argument("--city", default="Cairo Egypt", help="Target city (default: Cairo Egypt)")
    parser.add_argument("--depth", type=int, default=1, help="Scroll depth per query (default: 1)")
    parser.add_argument("--segments", default="", help="Comma-separated segment IDs (default: all)")
    parser.add_argument("--arabic", action="store_true", help="Include Arabic queries")
    parser.add_argument("--no-audit", action="store_true", help="Skip website/MX email audit")
    args = parser.parse_args()

    wanted = {s.strip() for s in args.segments.split(",") if s.strip()} if args.segments else None
    queries: list[tuple[str, str]] = []
    for seg in RACK_SEGMENTS:
        if wanted and seg["id"] not in wanted:
            continue
        queries.append((f"{seg['terms_en'][0]} {args.city}", "en"))
        if args.arabic and seg.get("terms_ar"):
            city_ar = "القاهرة" if "cairo" in args.city.lower() else args.city
            queries.append((f"{seg['terms_ar'][0]} {city_ar}", "ar"))

    stats = scrape_gmaps_queries(queries, depth=args.depth, extract_emails=True, run_audit=not args.no_audit)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
