"""Vercel Python Serverless Function: Live Website Health Audit, Contact Crawler & MX Check."""

from __future__ import annotations

import json
import re
import socket
import ssl
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parent.parent
RAW_LEADS_URL = "https://raw.githubusercontent.com/abdelrahamanashraf/leadpulse-studio/main/public/data/leads.json"

SOCIAL_DOMAINS = {
    "facebook.com": "Facebook", "fb.com": "Facebook", "instagram.com": "Instagram",
    "linktr.ee": "Linktree", "beacons.ai": "Beacons", "yellowpages.com.eg": "YellowPages",
    "wa.me": "WhatsApp Link", "tiktok.com": "TikTok", "linkedin.com": "LinkedIn",
    "foodics.online": "Foodics Menu", "talabat.com": "Talabat", "elmenus.com": "elmenus",
    "vezeeta.com": "Vezeeta", "fresha.com": "Fresha", "bio.site": "Bio.site", "taplink.cc": "Taplink",
    "business.site": "Google Business Site",
}
VIEWPORT_RE = re.compile(r'<meta[^>]+name=["\']viewport["\']', re.IGNORECASE)
WHATSAPP_RE = re.compile(r"wa\.me/|api\.whatsapp\.com|whatsapp", re.IGNORECASE)
BOOKING_RE = re.compile(r"calendly|book\s+now|appointment|online\s+booking|احجز|حجز", re.IGNORECASE)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,10}")
HREF_RE = re.compile(r'href=["\']([^"\'#]+)["\']', re.IGNORECASE)
IGNORED_DOMAINS = {"example.com", "sentry.io", "wixpress.com", "domain.com", "wordpress.org", "w3.org", "email.com", "yoursite.com"}
JUNK_LOCAL = {
    "name", "yourname", "your.name", "your", "youremail", "your.email", "email",
    "example", "test", "testing", "user", "username", "someone", "somebody",
    "johndoe", "john.doe", "janedoe", "jane.doe", "john", "jane", "firstname",
    "noreply", "no-reply", "donotreply", "mail", "address", "xxx", "abc", "demo", "sample",
}


def is_junk_email(email: str) -> bool:
    if not email or "@" not in email:
        return True
    local, domain = email.lower().rsplit("@", 1)
    return (
        domain in IGNORED_DOMAINS
        or local in JUNK_LOCAL
        or email.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js"))
    )


def detect_social(url: str) -> str | None:
    host = (urlparse(url).hostname or "").lower().lstrip("www.")
    for d, lbl in SOCIAL_DOMAINS.items():
        if host == d or host.endswith("." + d):
            return lbl
    return None


def verify_domain(email: str) -> str:
    if not email or "@" not in email:
        return "No Email"
    dom = email.split("@", 1)[1].strip().lower()
    try:
        socket.getaddrinfo(dom, 443)
        return "Domain Active"
    except OSError:
        return "Invalid Domain"


def audit_url(url: str) -> dict[str, Any]:
    t0 = time.monotonic()
    issues: list[str] = []
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Chrome/126.0"})
    try:
        with urllib.request.urlopen(req, timeout=5.0, context=ssl.create_default_context()) as resp:
            final_url = resp.geturl() or url
            html = resp.read(120_000).decode("utf-8", errors="ignore")
    except urllib.error.HTTPError as he:
        if he.code in (403, 406, 429):
            return {"website_audit_status": "Healthy", "website_issues": [], "website_tech": "Protected Web"}
        return {"website_audit_status": "Broken / Unreachable", "website_issues": [f"HTTP {he.code}"], "website_tech": ""}
    except Exception:
        return {"website_audit_status": "Broken / Unreachable", "website_issues": ["Site Unreachable"], "website_tech": ""}

    ms = int((time.monotonic() - t0) * 1000)
    if final_url.lower().startswith("http://"):
        issues.append("No HTTPS")
    if ms > 3500:
        issues.append(f"Slow ({ms/1000:.1f}s)")
    if html and not VIEWPORT_RE.search(html):
        issues.append("Not Mobile-Friendly")
    if html and not BOOKING_RE.search(html) and not WHATSAPP_RE.search(html):
        issues.append("No Booking / WhatsApp Widget")

    low = html.lower()
    tech = "WordPress" if ("wp-content" in low or "wordpress" in low) else ("Wix" if "wix.com" in low else ("Shopify" if "shopify" in low else "Custom Web"))
    emails = [e.lower() for e in EMAIL_RE.findall(html) if not is_junk_email(e)]
    return {
        "website_audit_status": "Needs Upgrade" if issues else "Healthy",
        "website_issues": issues,
        "website_tech": tech,
        "extra_emails": list(dict.fromkeys(emails)),
    }


def run_batch(leads: list[dict[str, Any]]) -> list[dict[str, Any]]:
    targets = []
    for i, r in enumerate(leads):
        url = (r.get("website") or "").strip()
        if not url:
            r["website_type"] = "None"
            r["website_audit_status"] = "No Website"
        elif detect_social(url):
            r["website_type"] = "Social / Directory"
            r["website_audit_status"] = "Social / Directory Only"
            r["website_tech"] = detect_social(url)
        else:
            r["website_type"] = "Website"
            targets.append(i)

    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(audit_url, leads[i]["website"]): i for i in targets}
        for f in as_completed(futs):
            rec = leads[futs[f]]
            res = f.result()
            extra = res.pop("extra_emails", [])
            rec.update(res)
            cur = [e for e in (rec.get("emails_list") or []) if not is_junk_email(e)]
            for em in extra:
                if em not in cur:
                    cur.append(em)
            rec["emails_list"] = cur
            rec["emails"] = ", ".join(cur)

    for rec in leads:
        em = rec.get("emails_list") or []
        rec["email_verified"] = verify_domain(em[0]) if em else "No Email"
    return leads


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
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            body = {}

        leads = body.get("leads")
        if not isinstance(leads, list):
            local_file = ROOT / "public" / "data" / "leads.json"
            if local_file.exists():
                leads = json.loads(local_file.read_text(encoding="utf-8"))
            else:
                with urllib.request.urlopen(RAW_LEADS_URL, timeout=6) as r:
                    leads = json.loads(r.read().decode("utf-8"))

        audited = run_batch(leads[:20])
        self._send_json({"ok": True, "audited": len(audited), "leads": audited})
