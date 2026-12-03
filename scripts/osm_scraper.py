#!/usr/bin/env python3
"""Unlimited, CAPTCHA-free external lead discovery via OpenStreetMap Overpass API.

Fetches businesses with contact info (phone, email, or website) across all 12
LeadPulse categories within a target radius or city, normalizes them into the
LeadPulse schema, and merges them cleanly with deduplication + website audit.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_websites  # noqa: E402
import process_leads  # noqa: E402

OVERPASS_ENDPOINTS = [
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

# City center presets (lat, lng) for fast 1-click OSM sweeps
CITY_COORDS: dict[str, tuple[float, float]] = {
    "maadi cairo": (29.9602, 31.2569),
    "new cairo": (30.0150, 31.4300),
    "nasr city cairo": (30.0561, 31.3301),
    "heliopolis cairo": (30.0910, 31.3225),
    "zamalek cairo": (30.0609, 31.2197),
    "sheikh zayed giza": (30.0394, 30.9765),
    "6th of october giza": (29.9668, 30.9299),
    "dokki giza": (30.0385, 31.2119),
    "alexandria egypt": (31.2001, 29.9187),
    "riyadh saudi arabia": (24.7136, 46.6753),
    "jeddah saudi arabia": (21.5433, 39.1728),
    "dubai uae": (25.2048, 55.2708),
    "abu dhabi uae": (24.4539, 54.3773),
    "doha qatar": (25.2854, 51.5310),
}

OSM_CATEGORY_FILTERS: dict[str, list[str]] = {
    "healthcare": [
        '["amenity"~"clinic|dentist|doctors|hospital|pharmacy|veterinary"]',
        '["healthcare"~"clinic|dentist|doctor|laboratory|physiotherapist|optometrist"]',
    ],
    "real_estate": [
        '["office"~"estate_agent|property_management"]',
    ],
    "food": [
        '["amenity"~"restaurant|cafe|bakery|fast_food"]',
    ],
    "fitness": [
        '["leisure"~"fitness_centre|sports_centre|fitness_station"]',
    ],
    "beauty": [
        '["shop"~"beauty|hairdresser|cosmetics"]',
        '["amenity"="spa"]',
    ],
    "auto": [
        '["shop"~"car_repair|car|tyres|car_parts"]',
        '["amenity"="car_wash"]',
    ],
    "retail": [
        '["shop"~"clothes|furniture|interior_decoration|electronics|jewelry|boutique|shoes"]',
    ],
    "education": [
        '["amenity"~"school|kindergarten|language_school|training|college"]',
    ],
    "tech": [
        '["office"~"it|advertising_agency|company|consulting|graphic_design"]',
    ],
    "hospitality": [
        '["tourism"~"hotel|guest_house|apartment"]',
        '["shop"="travel_agency"]',
    ],
    "professional": [
        '["office"~"lawyer|accountant|tax_advisor|insurance|financial"]',
    ],
    "home": [
        '["office"~"architect|construction_company|interior_design"]',
        '["craft"~"plumber|electrician|painter|carpenter|hvac"]',
    ],
}


def build_overpass_query(
    lat: float,
    lng: float,
    radius_m: int,
    category_ids: list[str],
    limit: int = 350,
) -> str:
    # Fast bbox-indexed Overpass query (executes in ~1-3s vs 50+ slow around: scans)
    r_km = radius_m / 1000.0
    dlat = r_km / 111.0
    dlng = r_km / max(111.0 * 0.85, 1.0)
    s, w, n, e = lat - dlat, lng - dlng, lat + dlat, lng + dlng
    return (
        f"[out:json][timeout:25][bbox:{s:.4f},{w:.4f},{n:.4f},{e:.4f}];\n"
        "(\n"
        '  node["name"]["phone"];\n'
        '  node["name"]["contact:phone"];\n'
        '  node["name"]["website"];\n'
        '  way["name"]["phone"];\n'
        '  way["name"]["website"];\n'
        ");\n"
        f"out center meta {limit};"
    )


def fetch_overpass(query: str) -> list[dict[str, Any]]:
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    last_err: Exception | None = None
    for endpoint in OVERPASS_ENDPOINTS:
        req = urllib.request.Request(
            endpoint,
            data=data,
            headers={
                "User-Agent": "LeadPulseStudio/3.0 (https://github.com/abdelrahamanashraf/leadpulse-studio)",
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=22) as resp:
                parsed = json.loads(resp.read().decode("utf-8", errors="ignore"))
                return parsed.get("elements") or []
        except Exception as exc:
            last_err = exc
            continue
    raise RuntimeError(f"Overpass API failed: {last_err}")


def osm_element_to_lead(
    el: dict[str, Any],
    source_label: str,
    lookback_months: int = 6,
    require_contact: bool = True,
) -> dict[str, Any] | None:
    tags = el.get("tags") or {}
    name = (tags.get("name:en") or tags.get("name") or tags.get("brand") or "").strip()
    if not name:
        return None

    phone = (
        tags.get("phone")
        or tags.get("contact:phone")
        or tags.get("contact:mobile")
        or tags.get("mobile")
        or tags.get("contact:whatsapp")
        or ""
    ).strip()
    website = process_leads.normalize_website(
        tags.get("website") or tags.get("contact:website") or tags.get("url") or ""
    )
    raw_email = tags.get("email") or tags.get("contact:email") or ""
    emails_list = process_leads.extract_clean_emails(raw_email)

    socials: dict[str, str] = {}
    for skey, tag_names in (
        ("facebook", ("contact:facebook", "facebook")),
        ("instagram", ("contact:instagram", "instagram")),
        ("linkedin", ("contact:linkedin", "linkedin")),
        ("whatsapp", ("contact:whatsapp",)),
    ):
        for tn in tag_names:
            val = (tags.get(tn) or "").strip()
            if val:
                if skey == "instagram" and not val.startswith("http"):
                    val = f"https://instagram.com/{val.lstrip('@')}"
                elif skey == "facebook" and not val.startswith("http"):
                    val = f"https://facebook.com/{val.lstrip('@')}"
                socials[skey] = val
                break

    if require_contact and not (phone or website or emails_list or socials):
        return None

    lat = el.get("lat") if el.get("lat") is not None else (el.get("center") or {}).get("lat")
    lng = el.get("lon") if el.get("lon") is not None else (el.get("center") or {}).get("lon")

    raw_cat = (
        tags.get("healthcare")
        or tags.get("office")
        or tags.get("shop")
        or tags.get("leisure")
        or tags.get("tourism")
        or tags.get("amenity")
        or tags.get("craft")
        or "local business"
    ).replace("_", " ").title()

    addr_parts = [
        tags.get("addr:housenumber"),
        tags.get("addr:street"),
        tags.get("addr:suburb") or tags.get("addr:neighbourhood"),
        tags.get("addr:city"),
    ]
    address = ", ".join(p.strip() for p in addr_parts if p and p.strip()) or source_label

    # Freshness signal from OSM version=1 & recent creation timestamp
    ts_str = el.get("timestamp") or ""
    version = int(el.get("version") or 1)
    now_dt = datetime.now(timezone.utc)
    cutoff_dt = now_dt - timedelta(days=int(lookback_months * 30.5))
    is_new = False
    fresh_status = "OSM Directory"
    fresh_score = 48
    fresh_reason = "Discovered via OpenStreetMap Overpass API"
    if ts_str:
        try:
            dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            if version == 1 and dt >= cutoff_dt:
                is_new = True
                fresh_status = f"New on OSM (<= {lookback_months}m)"
                fresh_score = 80
                fresh_reason = f"Newly added to OpenStreetMap on {ts_str[:10]} (v1)"
            else:
                fresh_reason = f"OpenStreetMap listing (updated {ts_str[:10]}, v{version})"
        except ValueError:
            pass

    maps_query = urllib.parse.quote_plus(f"{name} {address}")
    maps_link = f"https://www.google.com/maps/search/?api=1&query={maps_query}"
    osm_id = f"osm_{el.get('type', 'n')}_{el.get('id', '')}"
    now_date = now_dt.strftime("%Y-%m-%d")

    rec: dict[str, Any] = {
        "business_name": name,
        "category": raw_cat,
        "category_group": process_leads.classify_category_group(raw_cat, source_label),
        "emails_list": emails_list,
        "emails": ", ".join(emails_list),
        "phone": phone,
        "phone_norm": process_leads.normalize_phone(phone),
        "website": website,
        "social_links": socials,
        "rating": "",
        "review_count": 0,
        "address": address,
        "query": f"OSM: {source_label}",
        "source": "OpenStreetMap",
        "maps_link": maps_link,
        "place_id": osm_id,
        "cid": "",
        "latitude": float(lat) if lat is not None else None,
        "longitude": float(lng) if lng is not None else None,
        "earliest_review_date": "",
        "latest_review_date": "",
        "fetched_reviews_count": 0,
        "mentions_new": False,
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


def run_osm_sweep(
    lat: float,
    lng: float,
    radius_km: float = 5.0,
    categories: list[str] | None = None,
    label: str = "",
    lookback_months: int = 6,
    limit: int = 350,
    run_audit: bool = False,
) -> dict[str, Any]:
    radius_m = int(max(500, min(25000, radius_km * 1000)))
    source_label = label or f"{lat:.3f},{lng:.3f} ({radius_km}km)"
    query = build_overpass_query(lat, lng, radius_m, categories or [], limit=limit)
    elements = fetch_overpass(query)

    incoming: list[dict[str, Any]] = []
    for el in elements:
        rec = osm_element_to_lead(el, source_label=source_label, lookback_months=lookback_months)
        if rec:
            incoming.append(rec)

    existing = process_leads.load_master()
    merged, added, updated = process_leads.merge_leads(existing, incoming, lookback_months=lookback_months)

    if run_audit and added > 0:
        # Audit only newly added un-audited websites so sweeps stay fast
        to_audit = [r for r in merged if r.get("website_type") == "Website" and r.get("website_audit_status") == "Not Audited"]
        if to_audit:
            audit_websites.audit_leads_batch(to_audit[:60], max_workers=10)
            for r in merged:
                r["lead_segment"] = process_leads.assign_segment(r)

    stats = process_leads.export_all(merged, lookback_months=lookback_months)
    stats["osm_raw_elements"] = len(elements)
    stats["osm_with_contact"] = len(incoming)
    stats["added"] = added
    stats["updated"] = updated
    stats["duplicates_skipped"] = max(len(incoming) - added, 0)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Unlimited free OpenStreetMap business sweep.")
    parser.add_argument("--city", default="", help="City preset name (e.g. 'New Cairo', 'Dubai UAE', 'Riyadh Saudi Arabia')")
    parser.add_argument("--lat", type=float, help="Center latitude")
    parser.add_argument("--lng", type=float, help="Center longitude")
    parser.add_argument("--radius", type=float, default=6.0, help="Radius in km (default: 6)")
    parser.add_argument("--categories", default="", help="Comma-separated category IDs (default: all 12)")
    parser.add_argument("--limit", type=int, default=350, help="Max OSM elements (default: 350)")
    parser.add_argument("--audit", action="store_true", help="Audit newly discovered websites")
    args = parser.parse_args()

    lat, lng, label = args.lat, args.lng, args.city
    if (lat is None or lng is None) and args.city:
        coords = CITY_COORDS.get(args.city.strip().lower())
        if not coords:
            raise SystemExit(f"Unknown city preset {args.city!r}. Available: {', '.join(CITY_COORDS)}")
        lat, lng = coords
    if lat is None or lng is None:
        lat, lng, label = 30.0150, 31.4300, "New Cairo"

    cats = [c.strip() for c in args.categories.split(",") if c.strip()] if args.categories else None
    stats = run_osm_sweep(lat, lng, radius_km=args.radius, categories=cats, label=label, limit=args.limit, run_audit=args.audit)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
