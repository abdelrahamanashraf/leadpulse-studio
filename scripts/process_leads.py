#!/usr/bin/env python3
"""Deduplicate scraped Google Maps leads, detect businesses newer than N months,
and export rich Excel (with native charts), CSVs, and an animated HTML visual report.

Outputs:
  - data/master_leads.json              Persistent deduplicated lead database
  - output/leads.xlsx                   Excel workbook with 5 tabs + embedded charts:
                                          1. "New Last 6 Months"
                                          2. "Has Email"
                                          3. "Phone Only - No Website"
                                          4. "All Businesses"
                                          5. "Visual Dashboard" (KPIs + Bar & Pie Charts)
  - output/leads_visual_report.html     Standalone animated visual dashboard & showcase
  - output/new_last_6_months.csv        Businesses detected as newer than 6 months
  - output/has_email.csv                Leads with at least one email
  - output/phone_only_no_website.csv    Leads with phone and no email (no-website first)
  - output/all_leads.csv                All deduplicated leads
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from openpyxl import Workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_websites  # noqa: E402
import export_visual_report  # noqa: E402
import preview_generator  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
MASTER_FILE = DATA_DIR / "master_leads.json"

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
IGNORED_EMAIL_DOMAINS = {
    "example.com",
    "sentry.io",
    "wixpress.com",
    "domain.com",
    "email.com",
    "yoursite.com",
}

NEW_OPENING_RE = re.compile(
    r"\b(newly\s+opened|just\s+opened|grand\s+opening|new\s+branch|new\s+opening|opened\s+in\s+2026)\b|افتتاح|جديد",
    re.IGNORECASE,
)

CATEGORY_GROUPS: list[tuple[str, tuple[str, ...]]] = [
    ("Healthcare & Clinics", ("clinic", "dental", "dentist", "doctor", "hospital", "medical", "pharmacy", "lab", "physio", "dermatolog", "veterinar", "vet", "eye", "optician", "health", "therapy")),
    ("Real Estate", ("real estate", "property", "broker", "housing", "developer", "apartment", "mortgage", "estate")),
    ("Food & Beverage", ("restaurant", "cafe", "coffee", "bakery", "catering", "pizza", "burger", "sushi", "grill", "bistro", "patisserie", "dessert", "food", "dining", "bar")),
    ("Fitness & Wellness", ("gym", "fitness", "yoga", "pilates", "crossfit", "martial", "sport", "club", "pool", "wellness", "nutrition")),
    ("Beauty & Salons", ("salon", "barber", "beauty", "spa", "hair", "nail", "cosmetic", "aesthetic", "massage", "makeup")),
    ("Auto & Transport", ("car", "auto", "mechanic", "tire", "motor", "garage", "wash", "dealer", "rental", "transport", "logistics")),
    ("Retail & Shopping", ("store", "shop", "boutique", "mall", "market", "supermarket", "clothing", "fashion", "jewelry", "furniture", "electronics", "gift", "florist")),
    ("Education & Training", ("school", "academy", "training", "course", "tutor", "nursery", "kindergarten", "college", "university", "institute", "learning")),
    ("Tech & Agencies", ("software", "marketing", "agency", "advertising", "digital", "web", "design", "it ", "tech", "media", "studio", "printing")),
    ("Hospitality & Hotels", ("hotel", "resort", "hostel", "lodge", "travel", "tour", "tourism", "guesthouse")),
    ("Professional Services", ("law", "attorney", "lawyer", "accountant", "accounting", "tax", "consult", "insurance", "finance", "notary", "translation")),
    ("Home & Construction", ("interior", "architect", "construction", "contract", "plumb", "electric", "cleaning", "hvac", "maintenance", "decor", "landscape")),
]

EXPORT_COLUMNS = [
    ("business_name", "Business Name"),
    ("category_group", "Category Group"),
    ("category", "Google Category"),
    ("crm_status", "CRM Status"),
    ("opportunity_score", "Opportunity Score"),
    ("pitch_angle", "Pitch Angle"),
    ("website_type", "Website Type"),
    ("website_audit_status", "Website Audit"),
    ("freshness_status", "Freshness (6m)"),
    ("freshness_score", "Freshness Score"),
    ("earliest_review_date", "Earliest Review"),
    ("lead_segment", "Outreach Segment"),
    ("emails", "Email(s)"),
    ("email_verified", "Email MX Status"),
    ("phone", "Phone"),
    ("website", "Website"),
    ("social_summary", "Social Links"),
    ("rating", "Rating"),
    ("review_count", "Reviews"),
    ("address", "Address"),
    ("notes", "Notes"),
    ("query", "Source Query"),
    ("maps_link", "Google Maps Link"),
    ("place_id", "Place ID"),
]


def classify_category_group(category: str, query: str = "") -> str:
    text = f"{category} {query}".lower()
    for group_name, keywords in CATEGORY_GROUPS:
        if any(kw in text for kw in keywords):
            return group_name
    return "Other Local Business"


def normalize_phone(raw: Any) -> str:
    if not raw:
        return ""
    digits = re.sub(r"\D", "", str(raw))
    if not digits:
        return ""
    if digits.startswith("00") and len(digits) > 8:
        digits = digits[2:]
    if digits.startswith("0") and len(digits) in (10, 11):
        digits = "20" + digits[1:]
    return digits


def normalize_website(raw: Any) -> str:
    if not raw:
        return ""
    url = str(raw).strip()
    if not url or url.lower() in {"none", "null", "n/a", "-"}:
        return ""
    if "google.com/url?" in url:
        qs = parse_qs(urlparse(url).query)
        target = qs.get("q") or qs.get("url")
        if target:
            url = target[0]
    return url.strip()


def extract_clean_emails(raw: Any) -> list[str]:
    candidates: list[str] = []
    if not raw:
        return []
    if isinstance(raw, list):
        for item in raw:
            candidates.extend(extract_clean_emails(item))
    else:
        text = str(raw).strip()
        if not text:
            return []
        if text.startswith("[") and text.endswith("]"):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, list):
                    return extract_clean_emails(parsed)
            except json.JSONDecodeError:
                pass
        for part in re.split(r"[,;\s|]+", text):
            cleaned = part.strip().strip("<>\"'()[]{}").lower()
            if cleaned.startswith("mailto:"):
                cleaned = cleaned[7:]
            if EMAIL_RE.match(cleaned):
                if not audit_websites.is_junk_email(cleaned):
                    candidates.append(cleaned)
    seen: set[str] = set()
    unique: list[str] = []
    for email in candidates:
        if email not in seen:
            seen.add(email)
            unique.append(email)
    return unique


def clean_str(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip()


def parse_number(val: Any, is_int: bool = False) -> float | int | str:
    if val is None or val == "":
        return ""
    try:
        num = float(val)
        return int(round(num)) if is_int else round(num, 2)
    except (TypeError, ValueError):
        return ""


def parse_relative_when(when_text: str, now_dt: datetime) -> datetime | None:
    """Fallback parser for Google Maps strings like '3 months ago', 'a year ago', '2 weeks ago'."""
    if not when_text:
        return None
    s = when_text.lower().replace("edited", "").strip()
    m = re.search(r"(\d+|a|an)\s+(second|minute|hour|day|week|month|year)s?\s+ago", s)
    if not m:
        return None
    qty = 1 if m.group(1) in {"a", "an"} else int(m.group(1))
    unit = m.group(2)
    days_map = {
        "second": 0,
        "minute": 0,
        "hour": 0,
        "day": qty,
        "week": qty * 7,
        "month": int(qty * 30.5),
        "year": int(qty * 365),
    }
    return now_dt - timedelta(days=days_map[unit])


def extract_review_dates(raw: dict[str, Any], now_dt: datetime) -> tuple[list[datetime], bool]:
    """Extract all review timestamps from user_reviews and user_reviews_extended."""
    dates: list[datetime] = []
    mentions_new = False

    combined_reviews: list[dict[str, Any]] = []
    for key in ("user_reviews", "user_reviews_extended"):
        val = raw.get(key)
        if isinstance(val, list):
            combined_reviews.extend(item for item in val if isinstance(item, dict))

    seen_ids: set[str] = set()
    for rv in combined_reviews:
        rid = str(rv.get("review_id") or "")
        if rid and rid in seen_ids:
            continue
        if rid:
            seen_ids.add(rid)

        text_blob = " ".join(
            clean_str(rv.get(k))
            for k in ("Description", "text_original", "text_translated")
        )
        if text_blob and NEW_OPENING_RE.search(text_blob):
            mentions_new = True

        dt: datetime | None = None
        us = rv.get("posted_at_unix_micros")
        if isinstance(us, (int, float)) and us > 0:
            try:
                dt = datetime.fromtimestamp(us / 1_000_000, tz=timezone.utc)
            except (OSError, OverflowError, ValueError):
                dt = None
        if dt is None and rv.get("published_at"):
            pub = str(rv["published_at"]).strip()
            try:
                dt = datetime.fromisoformat(pub.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
            except ValueError:
                dt = None
        if dt is None and rv.get("When"):
            dt = parse_relative_when(str(rv["When"]), now_dt)
        if dt is not None:
            dates.append(dt)

    return dates, mentions_new


def evaluate_freshness(
    review_count: int | str,
    earliest_date_str: str,
    fetched_count: int,
    mentions_new: bool,
    lookback_months: int = 6,
) -> tuple[bool, str, int, str]:
    """Classify whether a business is newer than `lookback_months` (default 6 months)."""
    now_dt = datetime.now(timezone.utc)
    cutoff_dt = now_dt - timedelta(days=int(lookback_months * 30.5))
    rc = review_count if isinstance(review_count, int) else 0

    earliest_dt: datetime | None = None
    if earliest_date_str:
        try:
            earliest_dt = datetime.fromisoformat(earliest_date_str[:10]).replace(tzinfo=timezone.utc)
        except ValueError:
            earliest_dt = None

    # 1. Definite older review found -> Established
    if earliest_dt is not None and earliest_dt < cutoff_dt:
        age_days = (now_dt - earliest_dt).days
        age_months = max(lookback_months + 1, round(age_days / 30.5))
        score = max(5, min(30, 35 - int(age_days / 60)))
        return (
            False,
            f"Established (> {lookback_months}m)",
            score,
            f"Earliest review from {earliest_date_str} (~{age_months} months old)",
        )

    # 2. Brand new listing with 0 reviews
    if rc == 0 and fetched_count == 0:
        score = 88 if mentions_new else 82
        reason = "0 reviews on Google Maps — newly listed business"
        if mentions_new:
            reason += " + mentions new opening"
        return (True, "Brand New (0 Reviews)", score, reason)

    # 3. All reviews fetched AND earliest is within lookback window -> Confirmed New!
    if earliest_dt is not None and fetched_count >= rc and rc > 0:
        score = 98 if mentions_new else 95
        return (
            True,
            f"Confirmed New (<= {lookback_months}m)",
            score,
            f"All {rc} reviews posted since {earliest_date_str} (within last {lookback_months} months)",
        )

    # 4. Low review volume AND no review older than cutoff in sample -> Likely New
    if earliest_dt is not None and rc <= 30:
        score = 85 if mentions_new else 78
        return (
            True,
            f"Likely New (<= {lookback_months}m)",
            score,
            f"{rc} reviews; earliest checked review is {earliest_date_str} (no older review found)",
        )

    # 5. High review volume where only a small recent slice was fetched
    if earliest_dt is not None and rc > 30:
        if mentions_new and rc <= 60:
            return (
                True,
                f"Likely New (<= {lookback_months}m)",
                74,
                f"{rc} reviews since {earliest_date_str} + mentions new opening",
            )
        return (
            False,
            "Established (High Volume)",
            32,
            f"{rc} total reviews (only {fetched_count} recent reviews sampled — enable Deep Freshness Check to verify)",
        )

    # 6. Fallback when reviews weren't included in raw payload
    if rc <= 10:
        return (
            True,
            f"Likely New (<= {lookback_months}m)",
            70,
            f"Only {rc} total reviews on Google Maps",
        )
    return (False, "Unverified", 40, f"{rc} reviews (no review timestamps available)")


def normalize_record(
    raw: dict[str, Any], default_query: str = "", lookback_months: int = 6
) -> dict[str, Any]:
    now_dt = datetime.now(timezone.utc)
    title = clean_str(raw.get("title") or raw.get("name") or raw.get("business_name"))
    category = clean_str(raw.get("category") or raw.get("main_category"))
    if not category and isinstance(raw.get("categories"), list) and raw["categories"]:
        category = clean_str(raw["categories"][0])

    phone = clean_str(raw.get("phone") or raw.get("phone_number"))
    website = normalize_website(raw.get("website") or raw.get("web_site"))
    emails_list = extract_clean_emails(raw.get("emails") or raw.get("email"))
    maps_link = clean_str(raw.get("link") or raw.get("url") or raw.get("maps_link"))
    cid = clean_str(raw.get("cid"))
    place_id = clean_str(raw.get("place_id") or raw.get("data_id") or cid)
    address = clean_str(raw.get("address") or raw.get("complete_address"))
    if address.startswith("{") and isinstance(raw.get("complete_address"), dict):
        ca = raw["complete_address"]
        parts = [ca.get("street"), ca.get("city"), ca.get("state"), ca.get("country")]
        address = ", ".join(p for p in parts if p)
    elif isinstance(raw.get("complete_address"), dict) and not address:
        ca = raw["complete_address"]
        parts = [ca.get("street"), ca.get("city"), ca.get("state"), ca.get("country")]
        address = ", ".join(p for p in parts if p)

    rating = parse_number(
        raw.get("review_rating") if raw.get("review_rating") is not None else raw.get("rating"),
        is_int=False,
    )
    review_count = parse_number(
        raw.get("review_count") if raw.get("review_count") is not None else raw.get("reviews"),
        is_int=True,
    )
    query = clean_str(raw.get("query") or raw.get("input_id") or default_query)
    if not query or (len(query) == 36 and query.count("-") == 4):
        query = default_query or query

    lat = raw.get("latitude")
    lng = raw.get("longitude") if raw.get("longitude") is not None else raw.get("longtitude")
    try:
        lat = float(lat) if lat not in (None, "") else None
        lng = float(lng) if lng not in (None, "") else None
    except (TypeError, ValueError):
        lat, lng = None, None

    review_dates, rev_mentions_new = extract_review_dates(raw, now_dt)
    meta_blob = f"{title} {clean_str(raw.get('description'))} {clean_str(raw.get('status'))}"
    mentions_new = rev_mentions_new or bool(NEW_OPENING_RE.search(meta_blob))

    earliest_review = min(review_dates).strftime("%Y-%m-%d") if review_dates else ""
    latest_review = max(review_dates).strftime("%Y-%m-%d") if review_dates else ""
    fetched_count = len(review_dates)

    is_new, fresh_status, fresh_score, fresh_reason = evaluate_freshness(
        review_count=review_count,
        earliest_date_str=earliest_review,
        fetched_count=fetched_count,
        mentions_new=mentions_new,
        lookback_months=lookback_months,
    )

    now_date = now_dt.strftime("%Y-%m-%d")
    cat_group = classify_category_group(category, query)

    rec = {
        "business_name": title,
        "category": category,
        "category_group": cat_group,
        "emails_list": emails_list,
        "emails": ", ".join(emails_list),
        "phone": phone,
        "phone_norm": normalize_phone(phone),
        "website": website,
        "rating": rating,
        "review_count": review_count,
        "address": address,
        "query": query,
        "maps_link": maps_link,
        "place_id": place_id,
        "cid": cid,
        "latitude": lat,
        "longitude": lng,
        "earliest_review_date": earliest_review,
        "latest_review_date": latest_review,
        "fetched_reviews_count": fetched_count,
        "mentions_new": mentions_new,
        "is_new_6m": is_new,
        "freshness_status": fresh_status,
        "freshness_score": fresh_score,
        "freshness_reason": fresh_reason,
        "crm_status": "New",
        "notes": "",
        "follow_up_date": "",
        "first_seen": now_date,
        "last_seen": now_date,
    }
    return audit_websites.classify_record_offline(rec)


def compute_keys(rec: dict[str, Any]) -> list[str]:
    keys: list[str] = []
    if rec.get("place_id"):
        keys.append(f"pid:{rec['place_id'].lower()}")
    if rec.get("cid"):
        keys.append(f"cid:{rec['cid'].lower()}")
    if rec.get("maps_link") and "/maps/place/" in rec["maps_link"].lower():
        link_clean = rec["maps_link"].split("?")[0].rstrip("/").lower()
        if not link_clean.endswith("/maps/place"):
            keys.append(f"link:{link_clean}")
    if rec.get("phone_norm") and len(rec["phone_norm"]) >= 7:
        keys.append(f"phone:{rec['phone_norm']}")
    if not keys and rec.get("business_name"):
        name_norm = re.sub(r"\W+", "", rec["business_name"].lower())
        addr_norm = re.sub(r"\W+", "", rec.get("address", "").lower())[:40]
        if name_norm:
            keys.append(f"na:{name_norm}|{addr_norm}")
    return keys


def assign_segment(rec: dict[str, Any]) -> str:
    has_email = bool(rec.get("emails_list"))
    wtype = rec.get("website_type") or ("None" if not rec.get("website") else "Website")
    has_real_website = wtype == "Website"
    has_phone = bool(rec.get("phone"))
    if has_email:
        return "Has Email"
    if has_phone and not has_real_website:
        return "Phone Only - No Website (Hot)"
    if has_phone and has_real_website:
        return "Phone Only - Website Has No Email"
    if not has_real_website:
        return "No Website / No Phone"
    return "Website Only - No Contact"


def load_raw_file(
    path: Path, default_query: str = "", lookback_months: int = 6
) -> list[dict[str, Any]]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    if not text:
        return []

    records: list[dict[str, Any]] = []
    if path.suffix.lower() in {".json", ".jsonl"} or text.startswith(("{", "[")):
        if text.startswith("["):
            try:
                data = json.loads(text)
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict):
                            records.append(normalize_record(item, default_query, lookback_months))
                    return records
            except json.JSONDecodeError:
                pass
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
                if isinstance(item, dict):
                    records.append(normalize_record(item, default_query, lookback_months))
            except json.JSONDecodeError:
                continue
        return records

    with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            records.append(normalize_record(dict(row), default_query, lookback_months))
    return records


def load_master() -> list[dict[str, Any]]:
    if not MASTER_FILE.exists():
        return []
    try:
        data = json.loads(MASTER_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def merge_leads(
    existing: list[dict[str, Any]],
    incoming: list[dict[str, Any]],
    lookback_months: int = 6,
) -> tuple[list[dict[str, Any]], int, int]:
    merged: list[dict[str, Any]] = []
    key_to_idx: dict[str, int] = {}

    def register(rec: dict[str, Any]) -> None:
        idx = len(merged)
        merged.append(rec)
        for key in compute_keys(rec):
            key_to_idx.setdefault(key, idx)

    for rec in existing:
        rec["emails_list"] = extract_clean_emails(
            rec.get("emails_list") if "emails_list" in rec else rec.get("emails")
        )
        if not rec["emails_list"]:
            rec["email_verified"] = "No Email"
        rec["emails"] = ", ".join(rec["emails_list"])
        rec["phone_norm"] = normalize_phone(rec.get("phone"))
        rec["category_group"] = rec.get("category_group") or classify_category_group(
            rec.get("category", ""), rec.get("query", "")
        )
        if rec.get("source") != "OpenStreetMap" and not (
            rec.get("source") == "Firecrawl Maps" and not rec.get("earliest_review_date")
        ):
            is_new, fs, fsc, fr = evaluate_freshness(
                review_count=rec.get("review_count", 0),
                earliest_date_str=rec.get("earliest_review_date", ""),
                fetched_count=int(rec.get("fetched_reviews_count", 0) or 0),
                mentions_new=bool(rec.get("mentions_new", False)),
                lookback_months=lookback_months,
            )
            rec["is_new_6m"] = is_new
            rec["freshness_status"] = fs
            rec["freshness_score"] = fsc
            rec["freshness_reason"] = fr
        rec.setdefault("source", "Google Maps")
        rec.setdefault("crm_status", "New")
        rec.setdefault("notes", "")
        rec.setdefault("follow_up_date", "")
        audit_websites.classify_record_offline(rec)
        rec["lead_segment"] = assign_segment(rec)
        register(rec)

    added = 0
    updated = 0

    for rec in incoming:
        if not rec.get("business_name"):
            continue
        keys = compute_keys(rec)
        match_idx = None
        for key in keys:
            if key in key_to_idx:
                match_idx = key_to_idx[key]
                break

        if match_idx is None:
            rec["lead_segment"] = assign_segment(rec)
            register(rec)
            added += 1
        else:
            cur = merged[match_idx]
            changed = False
            cur_emails = list(cur.get("emails_list", []))
            for em in rec.get("emails_list", []):
                if em not in cur_emails:
                    cur_emails.append(em)
                    changed = True
            cur["emails_list"] = cur_emails
            cur["emails"] = ", ".join(cur_emails)

            for field in (
                "category",
                "phone",
                "website",
                "address",
                "maps_link",
                "place_id",
                "cid",
                "latitude",
                "longitude",
            ):
                if not cur.get(field) and rec.get(field):
                    cur[field] = rec[field]
                    changed = True

            for field in ("rating", "review_count"):
                if rec.get(field) != "" and cur.get(field) != rec.get(field):
                    cur[field] = rec[field]
                    changed = True

            # Keep the oldest known earliest_review_date and highest fetched review count
            inc_earliest = rec.get("earliest_review_date", "")
            cur_earliest = cur.get("earliest_review_date", "")
            if inc_earliest and (not cur_earliest or inc_earliest < cur_earliest):
                cur["earliest_review_date"] = inc_earliest
                changed = True
            inc_latest = rec.get("latest_review_date", "")
            cur_latest = cur.get("latest_review_date", "")
            if inc_latest and (not cur_latest or inc_latest > cur_latest):
                cur["latest_review_date"] = inc_latest
                changed = True
            if int(rec.get("fetched_reviews_count", 0) or 0) > int(cur.get("fetched_reviews_count", 0) or 0):
                cur["fetched_reviews_count"] = rec["fetched_reviews_count"]
                changed = True
            if rec.get("mentions_new"):
                cur["mentions_new"] = True

            cur["category_group"] = classify_category_group(cur.get("category", ""), cur.get("query", ""))
            is_new, fs, fsc, fr = evaluate_freshness(
                review_count=cur.get("review_count", 0),
                earliest_date_str=cur.get("earliest_review_date", ""),
                fetched_count=int(cur.get("fetched_reviews_count", 0) or 0),
                mentions_new=bool(cur.get("mentions_new", False)),
                lookback_months=lookback_months,
            )
            cur["is_new_6m"] = is_new
            cur["freshness_status"] = fs
            cur["freshness_score"] = fsc
            cur["freshness_reason"] = fr
            cur["phone_norm"] = normalize_phone(cur.get("phone"))
            cur["last_seen"] = rec.get("last_seen", cur.get("last_seen", ""))
            cur.setdefault("crm_status", "New")
            cur.setdefault("notes", "")
            cur.setdefault("follow_up_date", "")
            audit_websites.classify_record_offline(cur)
            cur["lead_segment"] = assign_segment(cur)

            for key in compute_keys(cur):
                key_to_idx.setdefault(key, match_idx)
            if changed:
                updated += 1

    return merged, added, updated


def split_leads(
    leads: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (new_last_6m, has_email, phone_only)."""
    new_6m = [r for r in leads if r.get("is_new_6m")]
    has_email = [r for r in leads if r.get("emails_list")]
    phone_only = [r for r in leads if not r.get("emails_list") and r.get("phone")]

    new_6m.sort(
        key=lambda r: (
            -int(r.get("freshness_score", 0)),
            0 if not r.get("website") else 1,
            r.get("business_name", "").lower(),
        )
    )
    has_email.sort(
        key=lambda r: (
            0 if r.get("is_new_6m") else 1,
            -(r["review_count"] if isinstance(r.get("review_count"), int) else -1),
            r.get("business_name", "").lower(),
        )
    )
    phone_only.sort(
        key=lambda r: (
            0 if r.get("is_new_6m") else 1,
            0 if not r.get("website") else 1,
            -(r["review_count"] if isinstance(r.get("review_count"), int) else -1),
            r.get("business_name", "").lower(),
        )
    )
    return new_6m, has_email, phone_only


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([label for _, label in EXPORT_COLUMNS])
        for rec in rows:
            writer.writerow([rec.get(key, "") for key, _ in EXPORT_COLUMNS])


def style_lead_sheet(ws, rows: list[dict[str, Any]], header_hex: str) -> None:
    header_fill = PatternFill("solid", fgColor=header_hex)
    header_font = Font(bold=True, color="FFFFFF", size=11)
    new_fill = PatternFill("solid", fgColor="E8F8F2")
    hot_fill = PatternFill("solid", fgColor="FFF4E5")
    link_font = Font(color="1155CC", underline="single")

    ws.append([label for _, label in EXPORT_COLUMNS])
    for col_idx in range(1, len(EXPORT_COLUMNS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 24

    for row_idx, rec in enumerate(rows, start=2):
        values = [rec.get(key, "") for key, _ in EXPORT_COLUMNS]
        ws.append(values)
        is_hot = rec.get("lead_segment") == "Phone Only - No Website (Hot)"
        is_new = bool(rec.get("is_new_6m"))
        for col_idx, (key, _) in enumerate(EXPORT_COLUMNS, start=1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.alignment = Alignment(vertical="center", wrap_text=False)
            if is_hot:
                cell.fill = hot_fill
            elif is_new:
                cell.fill = new_fill
            if key in {"website", "maps_link"} and isinstance(cell.value, str) and cell.value.startswith(("http://", "https://")):
                cell.hyperlink = cell.value
                cell.font = link_font

    ws.freeze_panes = "A2"
    last_col = get_column_letter(len(EXPORT_COLUMNS))
    ws.auto_filter.ref = f"A1:{last_col}{max(len(rows) + 1, 1)}"

    preferred_widths = {
        "business_name": 30,
        "category_group": 21,
        "category": 22,
        "crm_status": 14,
        "opportunity_score": 16,
        "pitch_angle": 48,
        "website_type": 18,
        "website_audit_status": 22,
        "freshness_status": 23,
        "freshness_score": 15,
        "earliest_review_date": 15,
        "lead_segment": 28,
        "emails": 32,
        "email_verified": 16,
        "phone": 17,
        "website": 32,
        "social_summary": 28,
        "rating": 9,
        "review_count": 10,
        "address": 36,
        "notes": 28,
        "query": 24,
        "maps_link": 20,
        "place_id": 20,
    }
    for col_idx, (key, _) in enumerate(EXPORT_COLUMNS, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = preferred_widths.get(key, 18)


def write_excel(
    path: Path,
    all_leads: list[dict[str, Any]],
    new_6m: list[dict[str, Any]],
    has_email: list[dict[str, Any]],
    phone_only: list[dict[str, Any]],
    lookback_months: int = 6,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()

    # Tab 1: New Last 6 Months
    ws_new = wb.active
    ws_new.title = f"New Last {lookback_months} Months"
    style_lead_sheet(ws_new, new_6m, header_hex="0F766E")

    # Tab 2: Has Email
    ws_email = wb.create_sheet(title="Has Email")
    style_lead_sheet(ws_email, has_email, header_hex="1D4ED8")

    # Tab 3: Phone Only - No Website
    ws_phone = wb.create_sheet(title="Phone Only - No Website")
    style_lead_sheet(ws_phone, phone_only, header_hex="B45309")

    # Tab 4: All Businesses
    ws_all = wb.create_sheet(title="All Businesses")
    style_lead_sheet(ws_all, all_leads, header_hex="334155")

    # Tab 5: Visual Dashboard (KPIs + Embedded Native Excel Charts)
    ws_dash = wb.create_sheet(title="Visual Dashboard")
    no_website_hot = sum(1 for r in phone_only if r.get("lead_segment") == "Phone Only - No Website (Hot)")
    website_no_email = sum(1 for r in phone_only if r.get("lead_segment") == "Phone Only - Website Has No Email")

    title_fill = PatternFill("solid", fgColor="0F172A")
    title_font = Font(bold=True, color="FFFFFF", size=14)
    sec_fill = PatternFill("solid", fgColor="1E293B")
    sec_font = Font(bold=True, color="FFFFFF", size=11)

    ws_dash["A1"] = f"LeadPulse Visual Dashboard (New Businesses <= {lookback_months} Months)"
    ws_dash["A1"].font = title_font
    ws_dash["A1"].fill = title_fill
    ws_dash["B1"].fill = title_fill
    ws_dash["C1"].fill = title_fill
    ws_dash.row_dimensions[1].height = 28

    kpis = [
        ("Last Updated (UTC)", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")),
        ("Total Unique Businesses", len(all_leads)),
        (f"New Last {lookback_months} Months", len(new_6m)),
        ("Has Email (Cold Email)", len(has_email)),
        ("Phone Only - No Website (Hot)", no_website_hot),
        ("Phone Only - Website No Email", website_no_email),
    ]
    for i, (label, val) in enumerate(kpis, start=3):
        ws_dash.cell(row=i, column=1, value=label).font = Font(bold=True)
        ws_dash.cell(row=i, column=2, value=val)

    # Table A: Category Breakdown (for native BarChart)
    cat_start_row = 11
    ws_dash.cell(row=cat_start_row, column=1, value="Category Group").font = sec_font
    ws_dash.cell(row=cat_start_row, column=1).fill = sec_fill
    ws_dash.cell(row=cat_start_row, column=2, value="Total Leads").font = sec_font
    ws_dash.cell(row=cat_start_row, column=2).fill = sec_fill
    ws_dash.cell(row=cat_start_row, column=3, value=f"New <= {lookback_months}m").font = sec_font
    ws_dash.cell(row=cat_start_row, column=3).fill = sec_fill

    cat_totals = Counter(r.get("category_group", "Other Local Business") for r in all_leads)
    cat_new = Counter(r.get("category_group", "Other Local Business") for r in new_6m)
    cat_rows = cat_totals.most_common()
    for offset, (cat_name, tot) in enumerate(cat_rows, start=1):
        r_idx = cat_start_row + offset
        ws_dash.cell(row=r_idx, column=1, value=cat_name)
        ws_dash.cell(row=r_idx, column=2, value=tot)
        ws_dash.cell(row=r_idx, column=3, value=cat_new.get(cat_name, 0))

    if cat_rows:
        bar = BarChart()
        bar.type = "col"
        bar.style = 10
        bar.title = f"Businesses by Category (Total vs New <= {lookback_months}m)"
        bar.y_axis.title = "Businesses"
        bar.x_axis.title = "Category"
        data_ref = Reference(ws_dash, min_col=2, max_col=3, min_row=cat_start_row, max_row=cat_start_row + len(cat_rows))
        cats_ref = Reference(ws_dash, min_col=1, min_row=cat_start_row + 1, max_row=cat_start_row + len(cat_rows))
        bar.add_data(data_ref, titles_from_data=True)
        bar.set_categories(cats_ref)
        bar.width = 18
        bar.height = 10
        ws_dash.add_chart(bar, "E3")

    # Table B: Outreach Segments (for native PieChart)
    seg_start_row = cat_start_row + max(len(cat_rows), 1) + 3
    ws_dash.cell(row=seg_start_row, column=1, value="Outreach Segment").font = sec_font
    ws_dash.cell(row=seg_start_row, column=1).fill = sec_fill
    ws_dash.cell(row=seg_start_row, column=2, value="Count").font = sec_font
    ws_dash.cell(row=seg_start_row, column=2).fill = sec_fill

    seg_data = [
        ("Has Email", len(has_email)),
        ("Phone Only - No Website (Hot)", no_website_hot),
        ("Phone Only - Website No Email", website_no_email),
        ("Other", max(0, len(all_leads) - len(has_email) - len(phone_only))),
    ]
    seg_data = [(k, v) for k, v in seg_data if v > 0]
    for offset, (seg_label, cnt) in enumerate(seg_data, start=1):
        r_idx = seg_start_row + offset
        ws_dash.cell(row=r_idx, column=1, value=seg_label)
        ws_dash.cell(row=r_idx, column=2, value=cnt)

    if seg_data:
        pie = PieChart()
        pie.title = "Outreach Segment Distribution"
        labels = Reference(ws_dash, min_col=1, min_row=seg_start_row + 1, max_row=seg_start_row + len(seg_data))
        values = Reference(ws_dash, min_col=2, min_row=seg_start_row, max_row=seg_start_row + len(seg_data))
        pie.add_data(values, titles_from_data=True)
        pie.set_categories(labels)
        pie.width = 14
        pie.height = 10
        ws_dash.add_chart(pie, "E20")

    ws_dash.column_dimensions["A"].width = 36
    ws_dash.column_dimensions["B"].width = 18
    ws_dash.column_dimensions["C"].width = 18

    wb.save(path)


def export_all(leads: list[dict[str, Any]], lookback_months: int = 6) -> dict[str, int]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for rec in leads:
        slinks = rec.get("social_links") or {}
        rec["social_summary"] = ", ".join(f"{k}: {v}" for k, v in slinks.items()) if isinstance(slinks, dict) else ""
        rec["preview_slug"] = preview_generator.slugify_lead(rec)
        rec.setdefault("touch_count", 0)

    MASTER_FILE.write_text(json.dumps(leads, indent=2, ensure_ascii=False), encoding="utf-8")

    # Sync static data snapshot for Vercel deployment (public/data/leads.json)
    public_data_dir = BASE_DIR / "public" / "data"
    public_data_dir.mkdir(parents=True, exist_ok=True)
    (public_data_dir / "leads.json").write_text(
        json.dumps(leads, ensure_ascii=False), encoding="utf-8"
    )

    new_6m, has_email, phone_only = split_leads(leads)
    write_csv(OUTPUT_DIR / f"new_last_{lookback_months}_months.csv", new_6m)
    write_csv(OUTPUT_DIR / "has_email.csv", has_email)
    write_csv(OUTPUT_DIR / "phone_only_no_website.csv", phone_only)
    write_csv(OUTPUT_DIR / "all_leads.csv", leads)
    write_excel(OUTPUT_DIR / "leads.xlsx", leads, new_6m, has_email, phone_only, lookback_months)
    export_visual_report.generate_visual_report(
        leads, OUTPUT_DIR / "leads_visual_report.html", lookback_months=lookback_months
    )

    no_website_hot = sum(1 for r in phone_only if r.get("lead_segment") == "Phone Only - No Website (Hot)")
    return {
        "total_unique": len(leads),
        "new_last_6m": len(new_6m),
        "has_email": len(has_email),
        "phone_only": len(phone_only),
        "no_website_hot": no_website_hot,
    }


def process_files(
    raw_files: list[Path],
    default_query: str = "",
    rebuild: bool = False,
    lookback_months: int = 6,
    run_audit: bool = False,
) -> dict[str, int]:
    prev_master = load_master()
    # Preserve CRM notes/status and prior audit results even when rebuilding from raw files
    saved_meta: dict[str, dict[str, Any]] = {}
    for rec in prev_master:
        meta = {
            "crm_status": rec.get("crm_status", "New"),
            "notes": rec.get("notes", ""),
            "follow_up_date": rec.get("follow_up_date", ""),
            "website_audit_status": rec.get("website_audit_status"),
            "website_issues": rec.get("website_issues"),
            "website_tech": rec.get("website_tech"),
            "website_load_ms": rec.get("website_load_ms"),
            "social_links": rec.get("social_links"),
            "email_verified": rec.get("email_verified"),
        }
        for k in compute_keys(rec):
            saved_meta[k] = meta

    existing = [] if rebuild else prev_master
    incoming: list[dict[str, Any]] = []
    for path in raw_files:
        inferred_query = default_query
        if not inferred_query:
            stem = path.stem
            if "__" in stem:
                inferred_query = stem.split("__", 1)[1].replace("_", " ")
        incoming.extend(load_raw_file(path, default_query=inferred_query, lookback_months=lookback_months))

    merged, added, updated = merge_leads(existing, incoming, lookback_months=lookback_months)

    if rebuild and saved_meta:
        for rec in merged:
            for k in compute_keys(rec):
                if k in saved_meta:
                    m = saved_meta[k]
                    if m.get("crm_status"):
                        rec["crm_status"] = m["crm_status"]
                    if m.get("notes"):
                        rec["notes"] = m["notes"]
                    if m.get("follow_up_date"):
                        rec["follow_up_date"] = m["follow_up_date"]
                    if m.get("website_audit_status") and m["website_audit_status"] not in {"Not Audited", "No Website", "Social / Directory Only"}:
                        rec["website_audit_status"] = m["website_audit_status"]
                        rec["website_issues"] = m.get("website_issues") or []
                        rec["website_tech"] = m.get("website_tech") or ""
                        rec["website_load_ms"] = m.get("website_load_ms")
                    if m.get("social_links"):
                        rec["social_links"] = m["social_links"]
                    if m.get("email_verified"):
                        rec["email_verified"] = m["email_verified"]
                    audit_websites.classify_record_offline(rec)
                    rec["lead_segment"] = assign_segment(rec)
                    break

    if run_audit:
        audit_websites.audit_leads_batch(merged)
        for rec in merged:
            rec["lead_segment"] = assign_segment(rec)

    stats = export_all(merged, lookback_months=lookback_months)
    stats["raw_loaded"] = len(incoming)
    stats["added"] = added
    stats["updated"] = updated
    stats["duplicates_skipped"] = max(len(incoming) - added, 0)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Deduplicate Google Maps results, detect businesses newer than N months, audit websites, and export Excel + visual HTML."
    )
    parser.add_argument("files", nargs="*", type=Path, help="Raw JSON/JSONL/CSV files to ingest.")
    parser.add_argument("--query", default="", help="Source query label.")
    parser.add_argument("--months", type=int, default=6, help="Freshness lookback window in months (default: 6).")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild from all files in data/raw/.")
    parser.add_argument("--audit", action="store_true", help="Run live HTTP/SSL/mobile website health audit on all leads.")
    args = parser.parse_args()

    files = list(args.files)
    if args.rebuild and not files:
        raw_dir = DATA_DIR / "raw"
        if raw_dir.exists():
            files = sorted(
                p
                for p in raw_dir.iterdir()
                if p.suffix.lower() in {".json", ".jsonl", ".csv"}
                and not p.name.endswith(".resume.json")
            )

    stats = process_files(
        files,
        default_query=args.query,
        rebuild=args.rebuild,
        lookback_months=args.months,
        run_audit=args.audit,
    )
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
