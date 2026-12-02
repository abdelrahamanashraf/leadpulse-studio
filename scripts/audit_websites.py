#!/usr/bin/env python3
"""Website classifier, lightweight health auditor, and software-house pitch generator.

Zero external dependencies (uses Python stdlib only).
Classifies social/directory-only URLs immediately offline, and optionally performs
fast concurrent HTTP/SSL/mobile/tech audits on real business websites.
"""

from __future__ import annotations

import re
import ssl
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable
from urllib.parse import urlparse

SOCIAL_DIRECTORY_DOMAINS: dict[str, str] = {
    "facebook.com": "Facebook",
    "fb.com": "Facebook",
    "m.facebook.com": "Facebook",
    "instagram.com": "Instagram",
    "linktr.ee": "Linktree",
    "beacons.ai": "Beacons",
    "bio.link": "Bio.link",
    "taplink.cc": "Taplink",
    "yellowpages.com.eg": "YellowPages",
    "yellowpages.com": "YellowPages",
    "wa.me": "WhatsApp Link",
    "api.whatsapp.com": "WhatsApp Link",
    "whatsapp.com": "WhatsApp Link",
    "tiktok.com": "TikTok",
    "twitter.com": "X / Twitter",
    "x.com": "X / Twitter",
    "linkedin.com": "LinkedIn",
    "youtube.com": "YouTube",
    "youtu.be": "YouTube",
    "foodics.online": "Foodics Menu",
    "talabat.com": "Talabat",
    "elmenus.com": "elmenus",
    "vezeeta.com": "Vezeeta",
    "booking.com": "Booking.com",
    "airbnb.com": "Airbnb",
    "business.site": "Google Business Site",
    "sites.google.com": "Google Sites",
}

VIEWPORT_RE = re.compile(r'<meta[^>]+name=["\']viewport["\']', re.IGNORECASE)
WHATSAPP_RE = re.compile(r"wa\.me/|api\.whatsapp\.com|whatsapp", re.IGNORECASE)
BOOKING_RE = re.compile(
    r"calendly|book\s+now|book\s+an?\s+appointment|schedule\s+appointment|online\s+booking|احجز|حجز\s+موعد",
    re.IGNORECASE,
)


def detect_social_platform(url: str) -> str | None:
    if not url:
        return None
    try:
        host = (urlparse(url).hostname or "").lower().lstrip("www.")
    except ValueError:
        return None
    for domain, label in SOCIAL_DIRECTORY_DOMAINS.items():
        if host == domain or host.endswith("." + domain):
            return label
    return None


def detect_tech_stack(html: str, headers: dict[str, str]) -> str:
    low = html.lower()
    powered = (headers.get("x-powered-by") or "").lower()
    if "wp-content" in low or "wp-includes" in low or "wordpress" in low:
        return "WordPress"
    if "wixstatic.com" in low or "wix.com" in low:
        return "Wix"
    if "cdn.shopify.com" in low or "shopify" in low:
        return "Shopify"
    if "squarespace" in low:
        return "Squarespace"
    if "webflow" in low:
        return "Webflow"
    if "__next_data__" in low or "/_next/" in low:
        return "Next.js"
    if "elementor" in low:
        return "WordPress"
    if "php" in powered:
        return "PHP / Custom"
    return "Custom Web"


def compute_pitch_and_score(rec: dict[str, Any]) -> tuple[int, str]:
    """Compute a 0-100 software-house opportunity score and specific 1-line pitch angle."""
    wtype = rec.get("website_type", "None")
    audit_status = rec.get("website_audit_status", "Not Audited")
    issues: list[str] = rec.get("website_issues") or []
    tech = rec.get("website_tech", "")
    is_new = bool(rec.get("is_new_6m", False))
    reviews = rec.get("review_count", 0)
    reviews = reviews if isinstance(reviews, int) else 0
    rating = rec.get("rating", "")
    cat = rec.get("category") or rec.get("category_group") or "business"
    has_phone = bool(rec.get("phone"))
    has_email = bool(rec.get("emails_list"))

    score = 35
    if is_new:
        score += 18
    if has_phone or has_email:
        score += 10
    if reviews >= 50:
        score += 10
    elif reviews >= 10:
        score += 5

    # Determine primary pitch angle
    if wtype == "None":
        score += 32
        if is_new:
            pitch = f"Newly opened {cat.lower()} with no website — ideal launch website & booking build"
        elif reviews >= 40:
            pitch = f"Established {cat.lower()} ({rating}★, {reviews} reviews) with no website — high-ROI flagship site"
        else:
            pitch = f"No website listed — strong prospect for a modern website & lead-capture funnel"
    elif wtype == "Social / Directory":
        score += 28
        platform = tech or "social page"
        if is_new:
            pitch = f"New business relying on {platform} only — needs an owned website to convert Google traffic"
        else:
            pitch = f"Using {platform} instead of a real website ({reviews} reviews) — ready to upgrade to an owned domain"
    elif audit_status == "Broken / Unreachable":
        score += 30
        pitch = f"Listed website is unreachable/broken — urgent redesign & recovery opportunity"
    elif issues:
        score += min(24, 9 * len(issues))
        top_issues = " & ".join(issues[:2])
        pitch = f"Website needs upgrade ({top_issues}) — pitch modern redesign"
    elif audit_status == "Healthy":
        score += 6
        if is_new:
            pitch = f"New business ({tech or 'active site'}) — pitch SEO, custom web app, or growth automation"
        else:
            pitch = f"Active {tech or 'website'} — pitch custom portal, booking/CRM integration, or redesign"
    else:
        score += 10
        pitch = f"Active listing — run Website Audit to uncover technical upgrade angles"

    return max(10, min(100, score)), pitch


def classify_record_offline(rec: dict[str, Any]) -> dict[str, Any]:
    """Fast zero-network classification of website type, initial audit status, and pitch."""
    website = (rec.get("website") or "").strip()
    if not website:
        rec["website_type"] = "None"
        rec["website_audit_status"] = "No Website"
        rec["website_issues"] = ["No Website"]
        rec["website_tech"] = ""
    else:
        social = detect_social_platform(website)
        if social:
            rec["website_type"] = "Social / Directory"
            rec["website_audit_status"] = "Social / Directory Only"
            rec["website_issues"] = [f"{social} Only"]
            rec["website_tech"] = social
        else:
            rec["website_type"] = "Website"
            if not rec.get("website_audit_status") or rec.get("website_audit_status") in {
                "No Website",
                "Social / Directory Only",
            }:
                rec["website_audit_status"] = "Not Audited"
                rec["website_issues"] = []
                if website.lower().startswith("http://"):
                    rec["website_issues"] = ["HTTP Only (No SSL)"]
            rec.setdefault("website_tech", "")

    score, pitch = compute_pitch_and_score(rec)
    rec["opportunity_score"] = score
    rec["pitch_angle"] = pitch
    return rec


def audit_single_url(url: str, timeout: float = 6.0) -> dict[str, Any]:
    """Inspect a live business website for SSL, speed, reachability, mobile viewport, and tech stack."""
    issues: list[str] = []
    tech = ""
    load_ms = None
    final_url = url
    status_code = None

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        },
    )

    t0 = time.monotonic()
    ssl_failed = False
    html = ""
    headers_map: dict[str, str] = {}

    try:
        ctx = ssl.create_default_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            status_code = getattr(resp, "status", 200)
            final_url = resp.geturl() or url
            headers_map = {k.lower(): v for k, v in resp.headers.items()}
            raw = resp.read(140_000)
            html = raw.decode("utf-8", errors="ignore")
    except ssl.SSLError:
        ssl_failed = True
        issues.append("SSL Certificate Error")
        try:
            unverified = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=timeout, context=unverified) as resp:
                status_code = getattr(resp, "status", 200)
                final_url = resp.geturl() or url
                headers_map = {k.lower(): v for k, v in resp.headers.items()}
                html = resp.read(140_000).decode("utf-8", errors="ignore")
        except Exception:
            return {
                "website_audit_status": "Broken / Unreachable",
                "website_issues": ["SSL Error / Unreachable"],
                "website_tech": "",
                "website_load_ms": None,
            }
    except urllib.error.HTTPError as he:
        status_code = he.code
        if he.code in (403, 406, 429):
            # Bot-protected live site (e.g. Cloudflare) — still alive
            return {
                "website_audit_status": "Healthy",
                "website_issues": ["HTTP Only"] if url.lower().startswith("http://") else [],
                "website_tech": "Protected Web",
                "website_load_ms": int((time.monotonic() - t0) * 1000),
            }
        return {
            "website_audit_status": "Broken / Unreachable",
            "website_issues": [f"HTTP {he.code} Error"],
            "website_tech": "",
            "website_load_ms": int((time.monotonic() - t0) * 1000),
        }
    except Exception:
        return {
            "website_audit_status": "Broken / Unreachable",
            "website_issues": ["Site Unreachable / Timeout"],
            "website_tech": "",
            "website_load_ms": None,
        }

    load_ms = int((time.monotonic() - t0) * 1000)

    if final_url.lower().startswith("http://"):
        issues.append("No HTTPS")
    if load_ms > 3500:
        issues.append(f"Slow ({load_ms / 1000:.1f}s)")
    if html and not VIEWPORT_RE.search(html):
        issues.append("Not Mobile-Friendly")

    tech = detect_tech_stack(html, headers_map) if html else ""
    has_booking = bool(BOOKING_RE.search(html)) if html else False
    has_wa = bool(WHATSAPP_RE.search(html)) if html else False
    if html and not has_booking and not has_wa:
        issues.append("No Booking / WhatsApp Widget")

    audit_status = "Needs Upgrade" if (issues or ssl_failed) else "Healthy"
    return {
        "website_audit_status": audit_status,
        "website_issues": issues,
        "website_tech": tech,
        "website_load_ms": load_ms,
        "http_status": status_code,
    }


def audit_leads_batch(
    leads: list[dict[str, Any]],
    max_workers: int = 8,
    progress_cb: Callable[[int, int, str], None] | None = None,
) -> list[dict[str, Any]]:
    """Classify all leads and concurrently audit real websites."""
    targets: list[int] = []
    for idx, rec in enumerate(leads):
        classify_record_offline(rec)
        if rec.get("website_type") == "Website" and rec.get("website"):
            targets.append(idx)

    total = len(targets)
    done = 0
    if targets:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            future_map = {
                pool.submit(audit_single_url, leads[i]["website"]): i for i in targets
            }
            for fut in as_completed(future_map):
                idx = future_map[fut]
                rec = leads[idx]
                try:
                    res = fut.result()
                    rec.update(res)
                except Exception:
                    rec["website_audit_status"] = "Broken / Unreachable"
                    rec["website_issues"] = ["Audit Failed"]
                score, pitch = compute_pitch_and_score(rec)
                rec["opportunity_score"] = score
                rec["pitch_angle"] = pitch
                done += 1
                if progress_cb:
                    progress_cb(done, total, rec.get("business_name", ""))

    return leads
