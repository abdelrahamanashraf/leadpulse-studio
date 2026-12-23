#!/usr/bin/env python3
"""Website classifier, deep multi-page contact/social crawler, free MX verifier,
and software-house opportunity scorer.

Zero external pip dependencies (Python stdlib only).
"""

from __future__ import annotations

import re
import socket
import ssl
import subprocess
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable
from urllib.parse import urljoin, urlparse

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
    "fresha.com": "Fresha",
    "bio.site": "Bio.site",
    "carrd.co": "Carrd",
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
EMAIL_EXTRACT_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,10}")
HREF_RE = re.compile(r'href=["\']([^"\'#]+)["\']', re.IGNORECASE)
IGNORED_EMAIL_DOMAINS = {
    "example.com", "sentry.io", "wixpress.com", "domain.com", "email.com",
    "yoursite.com", "wordpress.org", "w3.org", "schema.org", "googleapis.com",
}
CONTACT_PATH_HINTS = ("contact", "about", "اتصل", "تواصل")

# Placeholder / template addresses that appear in website themes and contact-form examples
JUNK_EMAIL_LOCAL_PARTS = {
    "name", "yourname", "your.name", "your", "youremail", "your.email", "email",
    "example", "test", "testing", "user", "username", "someone", "somebody",
    "johndoe", "john.doe", "janedoe", "jane.doe", "john", "jane", "firstname",
    "first.last", "firstname.lastname", "noreply", "no-reply", "donotreply",
    "mail", "address", "xxx", "abc", "demo", "sample",
}


def is_junk_email(email: str) -> bool:
    """Return True for placeholder, template, asset-filename, or ignored-domain addresses."""
    if not email or "@" not in email:
        return True
    local, domain = email.lower().rsplit("@", 1)
    if domain in IGNORED_EMAIL_DOMAINS:
        return True
    if local in JUNK_EMAIL_LOCAL_PARTS:
        return True
    if email.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")):
        return True
    # Long hex-like local parts are usually tracking IDs (e.g. Sentry DSNs)
    if len(local) >= 24 and re.fullmatch(r"[0-9a-f]+", local):
        return True
    return False

_MX_CACHE: dict[str, str] = {}


def verify_email_domain_mx(email: str) -> str:
    """Free DNS/MX domain verification (cached per domain)."""
    if not email or "@" not in email:
        return "No Email"
    domain = email.split("@", 1)[1].strip().lower()
    if not domain:
        return "Invalid Domain"
    if domain in _MX_CACHE:
        return _MX_CACHE[domain]

    status = "Unverified"
    # Try dig or nslookup for genuine MX record check
    for cmd in (["dig", "+short", "+time=2", "+tries=1", "MX", domain], ["nslookup", "-type=mx", domain]):
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
            out = (res.stdout or "").lower()
            if cmd[0] == "dig" and res.returncode == 0 and out.strip():
                status = "Verified (MX)"
                break
            if cmd[0] == "nslookup" and ("mail exchanger" in out or "mx" in out) and "can't find" not in out:
                status = "Verified (MX)"
                break
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            continue

    if status == "Unverified":
        try:
            socket.getaddrinfo(domain, 443)
            status = "Domain Active"
        except OSError:
            status = "Invalid Domain"

    _MX_CACHE[domain] = status
    return status


def extract_emails_from_html(html: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for match in EMAIL_EXTRACT_RE.findall(html or ""):
        em = match.strip().lower()
        if em in seen:
            continue
        domain = em.split("@", 1)[1]
        if is_junk_email(em):
            continue
        seen.add(em)
        found.append(em)
    return found


def extract_social_links(html: str) -> dict[str, str]:
    socials: dict[str, str] = {}
    for href in HREF_RE.findall(html or ""):
        h = href.strip()
        low = h.lower()
        if "instagram.com/" in low and "instagram" not in socials and "/p/" not in low:
            socials["instagram"] = h if h.startswith("http") else "https:" + h if h.startswith("//") else h
        elif ("facebook.com/" in low or "fb.com/" in low) and "facebook" not in socials and "sharer" not in low:
            socials["facebook"] = h if h.startswith("http") else "https:" + h if h.startswith("//") else h
        elif "linkedin.com/" in low and "linkedin" not in socials:
            socials["linkedin"] = h if h.startswith("http") else "https:" + h if h.startswith("//") else h
        elif ("wa.me/" in low or "api.whatsapp.com/" in low) and "whatsapp" not in socials:
            socials["whatsapp"] = h if h.startswith("http") else "https:" + h if h.startswith("//") else h
        elif "tiktok.com/@" in low and "tiktok" not in socials:
            socials["tiktok"] = h if h.startswith("http") else "https:" + h if h.startswith("//") else h
    return socials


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
    if "wp-content" in low or "wp-includes" in low or "wordpress" in low or "elementor" in low:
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
    if "php" in powered:
        return "PHP / Custom"
    return "Custom Web"


AGGREGATOR_PLATFORMS = {"Vezeeta", "Fresha", "elmenus", "Talabat", "Foodics Menu", "YellowPages", "Booking.com", "Airbnb"}
LINK_IN_BIO_PLATFORMS = {"Linktree", "Beacons", "Bio.link", "Taplink", "Bio.site", "Carrd"}
PRIME_PLAZAS = (
    ("medical park", "Medical Park"),
    ("cairo medical center", "CMC New Cairo"),
    ("cmc", "CMC New Cairo"),
    ("arkan", "Arkan Plaza"),
    ("park st", "Park St."),
    ("capital business park", "Capital Business Park"),
    ("trivium", "Trivium Square"),
    ("o1 mall", "O1 Mall"),
    ("point 90", "Point 90"),
    ("ozone", "Ozone Medical Mall"),
    ("waterway", "Waterway"),
)


def detect_prime_plaza(rec: dict[str, Any]) -> str:
    blob = f"{rec.get('address') or ''} {rec.get('query') or ''} {rec.get('business_name') or ''}".lower()
    for needle, label in PRIME_PLAZAS:
        if needle in blob:
            return label
    return ""


def compute_no_website_signal(rec: dict[str, Any]) -> str:
    wtype = rec.get("website_type", "None")
    audit_status = rec.get("website_audit_status", "Not Audited")
    tech = rec.get("website_tech", "") or rec.get("aggregator_platform", "")
    reviews = rec.get("review_count", 0)
    reviews = reviews if isinstance(reviews, int) else 0

    if audit_status == "Broken / Unreachable":
        return "Dead Website Rescue"
    if wtype == "Website":
        return ""
    if tech in AGGREGATOR_PLATFORMS:
        return "Aggregator Trapped"
    if tech in LINK_IN_BIO_PLATFORMS:
        return "Link-in-Bio Only"
    if reviews >= 50:
        return "High-Revenue · No Site"
    if detect_prime_plaza(rec):
        return "Prime Plaza · No Site"
    if wtype == "Social / Directory":
        return "Social / WhatsApp Only"
    return "No Website"


def compute_pitch_and_score(rec: dict[str, Any]) -> tuple[int, str]:
    wtype = rec.get("website_type", "None")
    audit_status = rec.get("website_audit_status", "Not Audited")
    issues: list[str] = rec.get("website_issues") or []
    tech = rec.get("website_tech", "") or rec.get("aggregator_platform", "")
    is_new = bool(rec.get("is_new_6m", False))
    reviews = rec.get("review_count", 0)
    reviews = reviews if isinstance(reviews, int) else 0
    rating = rec.get("rating", "")
    cat = rec.get("category") or rec.get("category_group") or "business"
    has_phone = bool(rec.get("phone"))
    has_email = bool(rec.get("emails_list"))
    signal = compute_no_website_signal(rec)
    plaza = detect_prime_plaza(rec)

    score = 35
    if is_new:
        score += 18
    if has_phone or has_email:
        score += 10
    if reviews >= 50:
        score += 12
    elif reviews >= 10:
        score += 5

    if signal == "Aggregator Trapped":
        score += 34
        platform = tech or "booking directory"
        pitch = f"Paying commissions on {platform} with no owned website — pitch direct commission-free booking/ordering portal"
    elif signal == "Link-in-Bio Only":
        score += 33
        platform = tech or "Linktree"
        pitch = f"Using {platform} link-in-bio instead of a real website — ready to upgrade to a full branded site"
    elif signal == "Dead Website Rescue":
        score += 33
        pitch = "Listed website on Google Maps is dead/broken — urgent website recovery & redesign opportunity"
    elif signal == "High-Revenue · No Site":
        score += 34
        pitch = f"High-revenue {cat.lower()} ({rating}★, {reviews} reviews) with no website — proven budget for flagship website & booking system"
    elif signal == "Prime Plaza · No Site":
        score += 32
        pitch = f"Prime {plaza} tenant ({cat.lower()}) with no owned website — high-budget web & booking prospect"
    elif wtype == "None":
        score += 30
        if is_new:
            pitch = f"Newly opened {cat.lower()} with no website — ideal launch website & booking build"
        elif reviews >= 30:
            pitch = f"Established {cat.lower()} ({rating}★, {reviews} reviews) with no website — high-ROI flagship site"
        else:
            pitch = "No website listed — strong prospect for a modern website & lead-capture funnel"
    elif wtype == "Social / Directory":
        score += 29
        platform = tech or "social page"
        if is_new:
            pitch = f"New business relying on {platform} only — needs an owned website to convert Google traffic"
        else:
            pitch = f"Using {platform} only ({reviews} reviews) — ready to upgrade to an owned domain & booking site"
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
        pitch = "Active listing — run Website Audit to uncover technical upgrade angles"

    return max(10, min(100, score)), pitch


def classify_record_offline(rec: dict[str, Any]) -> dict[str, Any]:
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

    rec.setdefault("social_links", {})
    if not rec.get("emails_list"):
        rec["email_verified"] = "No Email"
    else:
        rec.setdefault("email_verified", "Unverified")

    score, pitch = compute_pitch_and_score(rec)
    rec["no_website_signal"] = compute_no_website_signal(rec)
    rec["opportunity_score"] = score
    rec["pitch_angle"] = pitch
    return rec


def _fetch_html(url: str, timeout: float = 5.5, verify_ssl: bool = True) -> tuple[str, str, dict[str, str], int]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        },
    )
    ctx = ssl.create_default_context() if verify_ssl else ssl._create_unverified_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        status_code = getattr(resp, "status", 200)
        final_url = resp.geturl() or url
        headers_map = {k.lower(): v for k, v in resp.headers.items()}
        html = resp.read(140_000).decode("utf-8", errors="ignore")
        return html, final_url, headers_map, status_code


def audit_single_url(url: str, timeout: float = 5.5) -> dict[str, Any]:
    """Audit homepage + crawl up to 2 contact/about subpages for extra emails & social links."""
    issues: list[str] = []
    tech = ""
    t0 = time.monotonic()
    ssl_failed = False

    try:
        html, final_url, headers_map, status_code = _fetch_html(url, timeout=timeout, verify_ssl=True)
    except ssl.SSLError:
        ssl_failed = True
        issues.append("SSL Certificate Error")
        try:
            html, final_url, headers_map, status_code = _fetch_html(url, timeout=timeout, verify_ssl=False)
        except Exception:
            return {
                "website_audit_status": "Broken / Unreachable",
                "website_issues": ["SSL Error / Unreachable"],
                "website_tech": "",
                "website_load_ms": None,
                "extra_emails": [],
                "social_links": {},
            }
    except urllib.error.HTTPError as he:
        if he.code in (403, 406, 429):
            return {
                "website_audit_status": "Healthy",
                "website_issues": ["HTTP Only"] if url.lower().startswith("http://") else [],
                "website_tech": "Protected Web",
                "website_load_ms": int((time.monotonic() - t0) * 1000),
                "extra_emails": [],
                "social_links": {},
            }
        return {
            "website_audit_status": "Broken / Unreachable",
            "website_issues": [f"HTTP {he.code} Error"],
            "website_tech": "",
            "website_load_ms": int((time.monotonic() - t0) * 1000),
            "extra_emails": [],
            "social_links": {},
        }
    except Exception:
        return {
            "website_audit_status": "Broken / Unreachable",
            "website_issues": ["Site Unreachable / Timeout"],
            "website_tech": "",
            "website_load_ms": None,
            "extra_emails": [],
            "social_links": {},
        }

    load_ms = int((time.monotonic() - t0) * 1000)
    if final_url.lower().startswith("http://"):
        issues.append("No HTTPS")
    if load_ms > 3500:
        issues.append(f"Slow ({load_ms / 1000:.1f}s)")
    if html and not VIEWPORT_RE.search(html):
        issues.append("Not Mobile-Friendly")

    tech = detect_tech_stack(html, headers_map) if html else ""
    all_html = html
    extra_emails = extract_emails_from_html(html)
    socials = extract_social_links(html)

    # Multi-page crawl: follow up to 2 internal contact/about links to find hidden emails & socials
    base_host = (urlparse(final_url).hostname or "").lower()
    subpage_candidates: list[str] = []
    seen_sub: set[str] = set()
    for href in HREF_RE.findall(html):
        low = href.lower()
        if any(h in low for h in CONTACT_PATH_HINTS):
            full = urljoin(final_url, href)
            parsed = urlparse(full)
            if parsed.scheme in {"http", "https"} and (parsed.hostname or "").lower() == base_host:
                norm = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
                if norm not in seen_sub and norm.rstrip("/") != final_url.rstrip("/"):
                    seen_sub.add(norm)
                    subpage_candidates.append(norm)
                    if len(subpage_candidates) >= 2:
                        break

    for sub_url in subpage_candidates:
        try:
            sub_html, _, _, _ = _fetch_html(sub_url, timeout=4.0, verify_ssl=not ssl_failed)
            all_html += "\n" + sub_html
            for em in extract_emails_from_html(sub_html):
                if em not in extra_emails:
                    extra_emails.append(em)
            for k, v in extract_social_links(sub_html).items():
                socials.setdefault(k, v)
        except Exception:
            continue

    has_booking = bool(BOOKING_RE.search(all_html)) if all_html else False
    has_wa = bool(WHATSAPP_RE.search(all_html)) if all_html else False
    if html and not has_booking and not has_wa:
        issues.append("No Booking / WhatsApp Widget")

    audit_status = "Needs Upgrade" if (issues or ssl_failed) else "Healthy"
    return {
        "website_audit_status": audit_status,
        "website_issues": issues,
        "website_tech": tech,
        "website_load_ms": load_ms,
        "http_status": status_code,
        "extra_emails": extra_emails,
        "social_links": socials,
    }


def audit_leads_batch(
    leads: list[dict[str, Any]],
    max_workers: int = 8,
    progress_cb: Callable[[int, int, str], None] | None = None,
) -> list[dict[str, Any]]:
    """Classify all leads, deep-crawl websites for contacts/socials, and verify MX records."""
    targets: list[int] = []
    for idx, rec in enumerate(leads):
        classify_record_offline(rec)
        if rec.get("website_type") == "Website" and rec.get("website"):
            targets.append(idx)

    total = len(targets)
    done = 0
    if targets:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            future_map = {pool.submit(audit_single_url, leads[i]["website"]): i for i in targets}
            for fut in as_completed(future_map):
                idx = future_map[fut]
                rec = leads[idx]
                try:
                    res = fut.result()
                    extra_emails = res.pop("extra_emails", [])
                    socials = res.pop("social_links", {})
                    rec.update(res)
                    if socials:
                        merged_soc = dict(rec.get("social_links") or {})
                        merged_soc.update(socials)
                        rec["social_links"] = merged_soc
                    if extra_emails:
                        cur_emails = list(rec.get("emails_list") or [])
                        for em in extra_emails:
                            if em not in cur_emails:
                                cur_emails.append(em)
                        rec["emails_list"] = cur_emails
                        rec["emails"] = ", ".join(cur_emails)
                except Exception:
                    rec["website_audit_status"] = "Broken / Unreachable"
                    rec["website_issues"] = ["Audit Failed"]
                done += 1
                if progress_cb:
                    progress_cb(done, total, rec.get("business_name", ""))

    # Verify MX records for all leads that have an email
    for rec in leads:
        emails = rec.get("emails_list") or []
        if emails:
            rec["email_verified"] = verify_email_domain_mx(emails[0])
        else:
            rec["email_verified"] = "No Email"
        score, pitch = compute_pitch_and_score(rec)
        rec["no_website_signal"] = compute_no_website_signal(rec)
        rec["opportunity_score"] = score
        rec["pitch_angle"] = pitch

    return leads
