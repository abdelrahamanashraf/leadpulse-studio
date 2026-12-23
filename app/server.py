#!/usr/bin/env python3
"""LeadPulse Studio — Local iOS Liquid Glass web app for discovering businesses
newer than 6 months across all categories (English + Arabic), auditing websites,
tracking outreach CRM status, and exporting visual HTML reports + Excel workbooks.
"""

from __future__ import annotations

import argparse
import json
import math
import mimetypes
import queue
import random
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = BASE_DIR / "scripts"
STATIC_DIR = Path(__file__).resolve().parent / "static"
BIN_PATH = BASE_DIR / "bin" / "google-maps-scraper"
RAW_DIR = BASE_DIR / "data" / "raw"
OUTPUT_DIR = BASE_DIR / "output"
LOGS_DIR = BASE_DIR / "logs"

sys.path.insert(0, str(SCRIPTS_DIR))
import audit_websites  # noqa: E402
import export_visual_report  # noqa: E402
import osm_scraper  # noqa: E402
import preview_generator  # noqa: E402
import process_leads  # noqa: E402
import racks_scraper  # noqa: E402

CATEGORY_CATALOG: list[dict[str, Any]] = [
    {"id": "healthcare", "name": "Healthcare & Clinics", "terms": ["dental clinic", "dental implants", "orthodontist", "dermatology clinic", "laser clinic", "medical laboratory", "physiotherapy clinic", "eye clinic"], "terms_ar": ["عيادة اسنان", "مركز زراعة اسنان", "عيادة جلدية وليزر", "معمل تحاليل", "مركز طبي", "علاج طبيعي"]},
    {"id": "real_estate", "name": "Real Estate", "terms": ["real estate agency", "real estate developer", "real estate broker", "commercial real estate", "property management", "real estate consultancy"], "terms_ar": ["شركة عقارات", "تطوير عقاري", "وسيط عقاري", "تسويق عقاري", "ادارة املاك"]},
    {"id": "food", "name": "Food & Beverage", "terms": ["restaurant", "specialty coffee shop", "bakery", "patisserie", "catering service", "burger restaurant", "sushi restaurant"], "terms_ar": ["مطعم", "كافيه", "مخبز وحلواني", "كافيه مختص", "شركة كيترينج"]},
    {"id": "fitness", "name": "Fitness & Wellness", "terms": ["gym fitness center", "pilates studio", "crossfit gym", "yoga studio", "wellness center", "nutrition clinic"], "terms_ar": ["جيم", "نادي رياضي", "استوديو بيلاتس", "مركز لياقة", "عيادة تغذية"]},
    {"id": "beauty", "name": "Beauty & Salons", "terms": ["beauty salon", "barber shop", "spa", "nail salon", "aesthetic clinic", "hair salon"], "terms_ar": ["بيوتي سنتر", "صالون تجميل", "حلاق رجالي", "سبا", "مركز عناية بالبشرة"]},
    {"id": "auto", "name": "Auto & Transport", "terms": ["car service center", "car detailing", "auto repair", "car dealership", "car rental", "tire shop"], "terms_ar": ["مركز صيانة سيارات", "عناية بالسيارات", "معرض سيارات", "ايجار سيارات", "ميكانيكي سيارات"]},
    {"id": "retail", "name": "Retail & Boutiques", "terms": ["clothing boutique", "furniture store", "home decor shop", "jewelry store", "electronics store", "optician"], "terms_ar": ["متجر ملابس", "معرض اثاث", "ديكور منزلي", "محل مجوهرات", "محل نظارات"]},
    {"id": "education", "name": "Education & Training", "terms": ["training center", "nursery", "language academy", "international school", "coding bootcamp", "tutoring center"], "terms_ar": ["مركز تدريب", "حضانة", "اكاديمية لغات", "مدرسة دولية", "كورسات"]},
    {"id": "tech", "name": "Tech & Agencies", "terms": ["marketing agency", "software company", "creative studio", "advertising agency", "production house", "printing press"], "terms_ar": ["شركة تسويق", "شركة برمجة", "وكالة دعاية واعلان", "استوديو تصوير", "مطبعة"]},
    {"id": "hospitality", "name": "Hospitality & Hotels", "terms": ["boutique hotel", "travel agency", "serviced apartments", "tourism company", "resort"], "terms_ar": ["فندق", "شركة سياحة", "شقق فندقية", "منتجع"]},
    {"id": "professional", "name": "Professional Services", "terms": ["law firm", "accounting firm", "business consultancy", "audit firm", "insurance broker", "translation office"], "terms_ar": ["مكتب محاماة", "مكتب محاسبة", "استشارات اعمال", "مكتب ترجمة معتمد"]},
    {"id": "home", "name": "Home & Construction", "terms": ["interior design studio", "contracting company", "cleaning service", "architecture firm", "kitchen design", "solar energy company"], "terms_ar": ["شركة تشطيبات وديكور", "شركة مقاولات", "شركة نظافة", "مكتب هندسي", "تصميم مطابخ"]},
]

DEFAULT_LOCATIONS = [
    "Maadi Cairo",
    "New Cairo",
    "Nasr City Cairo",
    "Heliopolis Cairo",
    "Zamalek Cairo",
    "Sheikh Zayed Giza",
    "6th of October Giza",
    "Dokki Giza",
    "Alexandria Egypt",
    "Riyadh Saudi Arabia",
    "Jeddah Saudi Arabia",
    "Dubai UAE",
    "Abu Dhabi UAE",
    "Doha Qatar",
]

ARABIC_LOCATION_MAP = {
    "maadi cairo": "المعادي القاهرة",
    "new cairo": "التجمع الخامس القاهرة الجديدة",
    "nasr city cairo": "مدينة نصر القاهرة",
    "heliopolis cairo": "مصر الجديدة القاهرة",
    "zamalek cairo": "الزمالك القاهرة",
    "sheikh zayed giza": "الشيخ زايد الجيزة",
    "6th of october giza": "6 اكتوبر الجيزة",
    "dokki giza": "الدقي الجيزة",
    "mohandessin giza": "المهندسين الجيزة",
    "alexandria egypt": "الاسكندرية مصر",
    "riyadh saudi arabia": "الرياض السعودية",
    "jeddah saudi arabia": "جدة السعودية",
    "dubai uae": "دبي الامارات",
    "abu dhabi uae": "ابوظبي الامارات",
    "doha qatar": "الدوحة قطر",
}

VALID_CRM_STATUSES = {"New", "Contacted", "Replied", "Meeting", "Won", "Skipped"}
MASTER_LOCK = threading.Lock()
RACKS_LOCK = threading.Lock()
BUDGET_PATH = BASE_DIR / "data" / "ip_budget.json"
DAILY_SAFE_LIMIT = 200


def get_daily_budget() -> dict[str, Any]:
    today = datetime.now().strftime("%Y-%m-%d")
    used = 0
    if BUDGET_PATH.exists():
        try:
            d = json.loads(BUDGET_PATH.read_text(encoding="utf-8"))
            if d.get("date") == today:
                used = int(d.get("used", 0))
        except (json.JSONDecodeError, ValueError):
            pass
    return {"date": today, "used": used, "limit": DAILY_SAFE_LIMIT}


def add_daily_budget(count: int) -> dict[str, Any]:
    b = get_daily_budget()
    b["used"] += max(0, int(count))
    BUDGET_PATH.parent.mkdir(parents=True, exist_ok=True)
    BUDGET_PATH.write_text(json.dumps(b, indent=2), encoding="utf-8")
    return b


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def compute_bbox(lat: float, lng: float, radius_km: float) -> str:
    dlat = radius_km / 111.0
    dlng = radius_km / max(111.0 * math.cos(math.radians(lat)), 1e-5)
    return f"{lat - dlat:.5f},{lng - dlng:.5f},{lat + dlat:.5f},{lng + dlng:.5f}"


class ScanManager:
    """Runs multi-category scraping & website audit jobs in the background and streams SSE updates."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.running = False
        self.stop_requested = False
        self.current_proc: subprocess.Popen | None = None
        self.status: dict[str, Any] = {
            "running": False,
            "mode": "idle",
            "completed_queries": 0,
            "total_queries": 0,
            "current_query": "",
            "started_at": None,
            "last_finished_at": None,
            "added_this_run": 0,
            "new_6m_this_run": 0,
            "last_error": "",
        }
        self._subscribers: list[queue.Queue[dict[str, Any]]] = []

    def subscribe(self) -> queue.Queue[dict[str, Any]]:
        q: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=120)
        with self._lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue[dict[str, Any]]) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def broadcast(self, event_type: str, data: dict[str, Any]) -> None:
        msg = {"event": event_type, "data": data}
        with self._lock:
            dead = []
            for q in self._subscribers:
                try:
                    q.put_nowait(msg)
                except queue.Full:
                    dead.append(q)
            for q in dead:
                self._subscribers.remove(q)

    def start_scan(self, payload: dict[str, Any]) -> tuple[bool, str]:
        with self._lock:
            if self.running:
                return False, "A task is already running."

            cat_ids = payload.get("categories") or []
            locations = [loc.strip() for loc in (payload.get("locations") or []) if str(loc).strip()]
            custom_queries = [q.strip() for q in (payload.get("custom_queries") or []) if str(q).strip()]
            terms_per_cat = max(1, min(4, int(payload.get("terms_per_category", 1))))
            depth = max(1, min(10, int(payload.get("depth", 2))))
            months = max(1, min(24, int(payload.get("months", 6))))
            extract_emails = bool(payload.get("extract_emails", True))
            extra_reviews = bool(payload.get("extra_reviews", True))
            include_arabic = bool(payload.get("include_arabic", False))
            auto_audit = bool(payload.get("auto_audit", True))
            fast_mode = bool(payload.get("fast_mode", False))
            geo_lat = payload.get("geo_lat")
            geo_lng = payload.get("geo_lng")
            radius_km = max(0.5, min(30.0, float(payload.get("radius_km", 5.0))))
            grid_sweep = bool(payload.get("grid_sweep", False))
            grid_cell_km = max(0.5, min(5.0, float(payload.get("grid_cell_km", 1.5))))
            use_nearby = geo_lat is not None and geo_lng is not None
            try:
                if use_nearby:
                    geo_lat = float(geo_lat)
                    geo_lng = float(geo_lng)
            except (TypeError, ValueError):
                use_nearby = False

            queries: list[tuple[str, str]] = []  # (query_text, lang)
            cat_map = {c["id"]: c for c in CATEGORY_CATALOG}
            if use_nearby and cat_ids:
                for cid in cat_ids:
                    cat = cat_map.get(cid)
                    if not cat:
                        continue
                    for term in cat["terms"][:terms_per_cat]:
                        queries.append((term, "en"))
                    if include_arabic:
                        for term_ar in cat.get("terms_ar", [])[:terms_per_cat]:
                            queries.append((term_ar, "ar"))
            elif cat_ids and locations:
                for cid in cat_ids:
                    cat = cat_map.get(cid)
                    if not cat:
                        continue
                    for term in cat["terms"][:terms_per_cat]:
                        for loc in locations:
                            queries.append((f"{term} {loc}", "en"))
                    if include_arabic:
                        for term_ar in cat.get("terms_ar", [])[:terms_per_cat]:
                            for loc in locations:
                                loc_ar = ARABIC_LOCATION_MAP.get(loc.lower(), loc)
                                queries.append((f"{term_ar} {loc_ar}", "ar"))
            for q in custom_queries:
                has_ar = any("\u0600" <= ch <= "\u06ff" for ch in q)
                queries.append((q, "ar" if has_ar else "en"))

            seen = set()
            unique_queries: list[tuple[str, str]] = []
            for q, lang in queries:
                ql = q.lower()
                if ql not in seen:
                    seen.add(ql)
                    unique_queries.append((q, lang))

            if not unique_queries:
                return False, "Select at least one category + location (or drop a Nearby pin), or enter a custom query."

            self.running = True
            self.stop_requested = False
            self.status = {
                "running": True,
                "mode": "grid" if (use_nearby and grid_sweep) else ("nearby" if use_nearby else "scan"),
                "completed_queries": 0,
                "total_queries": len(unique_queries),
                "current_query": unique_queries[0][0],
                "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "last_finished_at": self.status.get("last_finished_at"),
                "added_this_run": 0,
                "new_6m_this_run": 0,
                "last_error": "",
            }

        geo_opts = {
            "use_nearby": use_nearby,
            "lat": geo_lat,
            "lng": geo_lng,
            "radius_km": radius_km,
            "grid_sweep": grid_sweep,
            "grid_cell_km": grid_cell_km,
            "fast_mode": fast_mode,
        }
        t = threading.Thread(
            target=self._run_scan_worker,
            args=(unique_queries, depth, months, extract_emails, extra_reviews, auto_audit, geo_opts),
            daemon=True,
        )
        t.start()
        mode_lbl = "Geo-Grid Deep Sweep" if (use_nearby and grid_sweep) else ("Nearby Scan" if use_nearby else "Scan")
        return True, f"Started {mode_lbl} for {len(unique_queries)} queries."

    def start_audit(self, months: int = 6) -> tuple[bool, str]:
        with self._lock:
            if self.running:
                return False, "Another task is already running."
            self.running = True
            self.stop_requested = False
            self.status = {
                "running": True,
                "mode": "audit",
                "completed_queries": 0,
                "total_queries": 0,
                "current_query": "Auditing business websites…",
                "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "last_finished_at": self.status.get("last_finished_at"),
                "added_this_run": 0,
                "new_6m_this_run": 0,
                "last_error": "",
            }

        t = threading.Thread(target=self._run_audit_worker, args=(months,), daemon=True)
        t.start()
        return True, "Started live website health audit."

    def stop_scan(self) -> None:
        with self._lock:
            self.stop_requested = True
            if self.current_proc and self.current_proc.poll() is None:
                try:
                    self.current_proc.terminate()
                except OSError:
                    pass
        self.broadcast("log", {"message": "Stop requested — finishing cleanly…"})

    def _run_audit_worker(self, months: int) -> None:
        self.broadcast("status", dict(self.status))
        try:
            with MASTER_LOCK:
                leads = process_leads.load_master()

            def on_prog(done: int, total: int, name: str) -> None:
                with self._lock:
                    self.status["completed_queries"] = done
                    self.status["total_queries"] = total
                    self.status["current_query"] = f"Auditing {name}"
                self.broadcast("status", dict(self.status))
                self.broadcast("log", {"message": f"Audited [{done}/{total}] {name}"})

            audited = audit_websites.audit_leads_batch(leads, max_workers=8, progress_cb=on_prog)
            with MASTER_LOCK:
                merged, _, _ = process_leads.merge_leads(audited, [], lookback_months=months)
                for r in merged:
                    r["lead_segment"] = process_leads.assign_segment(r)
                process_leads.export_all(merged, lookback_months=months)
        except Exception as exc:
            with self._lock:
                self.status["last_error"] = str(exc)
            self.broadcast("log", {"message": f"Audit error: {exc}"})
        finally:
            with self._lock:
                self.running = False
                self.status["running"] = False
                self.status["mode"] = "idle"
                self.status["current_query"] = ""
                self.status["last_finished_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            self.broadcast("done", dict(self.status))

    def _run_scan_worker(
        self,
        queries: list[tuple[str, str]],
        depth: int,
        months: int,
        extract_emails: bool,
        extra_reviews: bool,
        auto_audit: bool,
        geo_opts: dict[str, Any],
    ) -> None:
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        self.broadcast("status", dict(self.status))

        try:
            for idx, (query, lang) in enumerate(queries):
                if self.stop_requested:
                    break
                if idx > 0:
                    time.sleep(random.uniform(1.2, 2.6))  # Gentle anti-CAPTCHA pacing

                with self._lock:
                    self.status["current_query"] = query
                    self.status["completed_queries"] = idx
                self.broadcast("status", dict(self.status))
                self.broadcast("log", {"message": f"[{idx + 1}/{len(queries)}] Scanning ({lang.upper()}): {query}"})

                ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
                slug = "".join(ch if ch.isalnum() else "_" for ch in query.lower()).strip("_")[:55] or "query"
                out_path = RAW_DIR / f"{ts}__{slug}.jsonl"

                with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as tf:
                    tf.write(query + "\n")
                    input_path = Path(tf.name)

                cmd = [
                    str(BIN_PATH),
                    "-input",
                    str(input_path),
                    "-results",
                    str(out_path),
                    "-json",
                    "-depth",
                    str(depth),
                    "-c",
                    "2",
                    "-lang",
                    lang,
                    "-resume",
                    "-exit-on-inactivity",
                    "45s",
                ]
                if geo_opts.get("use_nearby"):
                    lat = geo_opts["lat"]
                    lng = geo_opts["lng"]
                    rad_km = geo_opts["radius_km"]
                    if geo_opts.get("grid_sweep"):
                        bbox = compute_bbox(lat, lng, rad_km)
                        cmd.extend([
                            "-grid-bbox", bbox,
                            "-grid-cell", str(geo_opts.get("grid_cell_km", 1.5)),
                            "-grid-strict",
                        ])
                    else:
                        cmd.extend([
                            "-geo", f"{lat:.6f},{lng:.6f}",
                            "-radius", str(int(rad_km * 1000)),
                        ])
                if geo_opts.get("fast_mode"):
                    cmd.append("-fast-mode")
                if extract_emails:
                    cmd.append("-email")
                if extra_reviews and not geo_opts.get("fast_mode"):
                    cmd.append("-extra-reviews")

                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    cwd=str(BASE_DIR),
                )
                with self._lock:
                    self.current_proc = proc

                assert proc.stdout is not None
                # Safety watchdog: terminate if a single query runs > 240s so grid sweeps never hang
                def _watchdog(p: subprocess.Popen, qname: str) -> None:
                    if p.poll() is None:
                        self.broadcast("log", {"message": f"Watchdog timeout reached for {qname} — finalizing collected leads…"})
                        try:
                            p.terminate()
                        except OSError:
                            pass

                wd = threading.Timer(240.0, _watchdog, args=(proc, query))
                wd.daemon = True
                wd.start()
                try:
                    for line in proc.stdout:
                        low = line.lower()
                        if "places found" in low or "processing email" in low or "error" in low:
                            self.broadcast("log", {"message": line.strip()[:160]})
                    proc.wait()
                finally:
                    wd.cancel()

                try:
                    input_path.unlink(missing_ok=True)
                except OSError:
                    pass

                if out_path.exists() and out_path.stat().st_size > 0:
                    with MASTER_LOCK:
                        stats = process_leads.process_files(
                            [out_path],
                            default_query=query,
                            lookback_months=months,
                            run_audit=auto_audit,
                        )
                    add_daily_budget(stats.get("raw_loaded", 0))
                    with self._lock:
                        self.status["added_this_run"] += stats.get("added", 0)
                        self.status["new_6m_this_run"] = stats.get("new_last_6m", 0)
                        self.status["completed_queries"] = idx + 1
                    self.broadcast("progress", {"query": query, "stats": stats, "status": dict(self.status)})
                else:
                    with self._lock:
                        self.status["completed_queries"] = idx + 1
                    self.broadcast("log", {"message": f"No results returned for {query}"})
        except Exception as exc:
            with self._lock:
                self.status["last_error"] = str(exc)
            self.broadcast("log", {"message": f"Error: {exc}"})
        finally:
            with self._lock:
                self.running = False
                self.current_proc = None
                self.status["running"] = False
                self.status["mode"] = "idle"
                self.status["current_query"] = ""
                self.status["last_finished_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            self.broadcast("done", dict(self.status))


SCANNER = ScanManager()


def build_leads_response(
    months: int,
    ref_lat: float | None = None,
    ref_lng: float | None = None,
) -> dict[str, Any]:
    with MASTER_LOCK:
        leads = process_leads.load_master()

    evaluated = []
    for rec in leads:
        r = dict(rec)
        if r.get("source") != "OpenStreetMap":
            is_new, fs, fsc, fr = process_leads.evaluate_freshness(
                review_count=r.get("review_count", 0),
                earliest_date_str=r.get("earliest_review_date", ""),
                fetched_count=int(r.get("fetched_reviews_count", 0) or 0),
                mentions_new=bool(r.get("mentions_new", False)),
                lookback_months=months,
            )
            r["is_new_6m"] = is_new
            r["freshness_status"] = fs
            r["freshness_score"] = fsc
            r["freshness_reason"] = fr
        r.setdefault("source", "Google Maps")
        r["category_group"] = r.get("category_group") or process_leads.classify_category_group(
            r.get("category", ""), r.get("query", "")
        )
        r.setdefault("crm_status", "New")
        r.setdefault("notes", "")
        r.setdefault("follow_up_date", "")
        r.setdefault("touch_count", 0)
        r["preview_slug"] = preview_generator.slugify_lead(r)
        audit_websites.classify_record_offline(r)
        r["lead_segment"] = process_leads.assign_segment(r)
        if ref_lat is not None and ref_lng is not None and isinstance(r.get("latitude"), (int, float)) and isinstance(r.get("longitude"), (int, float)):
            r["distance_km"] = haversine_km(ref_lat, ref_lng, float(r["latitude"]), float(r["longitude"]))
        else:
            r["distance_km"] = None
        evaluated.append(r)

    evaluated.sort(
        key=lambda r: (
            -int(r.get("opportunity_score", 0)),
            0 if r.get("is_new_6m") else 1,
            r.get("business_name", "").lower(),
        )
    )

    crm_counts = Counter(r.get("crm_status", "New") for r in evaluated)
    social_only = sum(1 for r in evaluated if r.get("website_type") == "Social / Directory")
    no_web = sum(1 for r in evaluated if r.get("website_type") == "None")
    needs_upgrade = sum(
        1 for r in evaluated if r.get("website_audit_status") in {"Broken / Unreachable", "Needs Upgrade"}
    )

    return {
        "months": months,
        "engine_mode": "local",
        "total": len(evaluated),
        "new_count": sum(1 for r in evaluated if r.get("is_new_6m")),
        "email_count": sum(1 for r in evaluated if r.get("emails_list")),
        "hot_no_website": no_web + social_only,
        "no_website_only": no_web,
        "social_only_count": social_only,
        "needs_upgrade_count": needs_upgrade,
        "crm_counts": dict(crm_counts),
        "daily_budget": get_daily_budget(),
        "scan_status": dict(SCANNER.status),
        "leads": evaluated,
    }


def update_lead_crm(body: dict[str, Any]) -> tuple[bool, str, dict[str, Any] | None]:
    place_id = str(body.get("place_id") or "").strip()
    business_name = str(body.get("business_name") or "").strip()
    crm_status = body.get("crm_status")
    notes = body.get("notes")
    follow_up_date = body.get("follow_up_date")
    touch_count = body.get("touch_count")
    months = max(1, min(24, int(body.get("months", 6))))

    if crm_status is not None and crm_status not in VALID_CRM_STATUSES:
        return False, f"Invalid CRM status: {crm_status}", None

    with MASTER_LOCK:
        leads = process_leads.load_master()
        target = None
        for rec in leads:
            if place_id and rec.get("place_id") == place_id:
                target = rec
                break
        if target is None and business_name:
            for rec in leads:
                if rec.get("business_name") == business_name:
                    target = rec
                    break
        if target is None:
            return False, "Lead not found.", None

        if crm_status is not None:
            target["crm_status"] = crm_status
        if notes is not None:
            target["notes"] = str(notes).strip()
        if follow_up_date is not None:
            target["follow_up_date"] = str(follow_up_date).strip()
        if touch_count is not None:
            target["touch_count"] = max(0, int(touch_count))

        process_leads.export_all(leads, lookback_months=months)
        return True, "CRM updated", dict(target)


class AppHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def send_json(self, obj: Any, status: int = 200) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def send_file(self, path: Path, as_attachment: bool = False) -> None:
        if not path.exists():
            self.send_json({"error": f"File not found: {path.name}"}, status=404)
            return
        data = path.read_bytes()
        ctype, _ = mimetypes.guess_type(str(path))
        if not ctype:
            ctype = "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if as_attachment:
            self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            self.send_file(STATIC_DIR / "index.html")
            return

        if path in ("/9u-rack", "/9u-rack.html"):
            self.send_file(BASE_DIR / "public" / "9u-rack.html")
            return

        if path.startswith("/racks/"):
            rel_name = path.split("/racks/", 1)[1]
            safe_path = (BASE_DIR / "public" / "racks" / rel_name).resolve()
            if str(safe_path).startswith(str((BASE_DIR / "public" / "racks").resolve())) and safe_path.is_file():
                self.send_file(safe_path)
                return

        if path.startswith("/preview/"):
            slug = path.rstrip("/").rsplit("/", 1)[-1]
            lang = (qs.get("lang") or ["en"])[0]
            with MASTER_LOCK:
                leads = process_leads.load_master()
            match = preview_generator.find_lead_by_slug(leads, slug)
            if not match:
                self.send_json({"error": "Preview lead not found"}, status=404)
                return
            html_bytes = preview_generator.render_preview_html(match, lang=lang).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html_bytes)))
            self.end_headers()
            self.wfile.write(html_bytes)
            return

        if path == "/api/health":
            self.send_json({"ok": True, "running": SCANNER.running})
            return

        if path == "/api/categories":
            self.send_json({"categories": CATEGORY_CATALOG, "default_locations": DEFAULT_LOCATIONS})
            return

        if path == "/api/leads":
            months = max(1, min(24, int((qs.get("months") or ["6"])[0])))
            ref_lat = float(qs["lat"][0]) if "lat" in qs and qs["lat"][0] else None
            ref_lng = float(qs["lng"][0]) if "lng" in qs and qs["lng"][0] else None
            self.send_json(build_leads_response(months, ref_lat=ref_lat, ref_lng=ref_lng))
            return

        if path == "/api/racks":
            with RACKS_LOCK:
                rleads = racks_scraper.load_racks_master()
            self.send_json({
                "engine_mode": "local",
                "total": len(rleads),
                "tier1": sum(1 for r in rleads if "Tier 1" in (r.get("rack_tier") or "")),
                "tier2": sum(1 for r in rleads if "Tier 2" in (r.get("rack_tier") or "")),
                "tier3": sum(1 for r in rleads if "Tier 3" in (r.get("rack_tier") or "")),
                "has_email": sum(1 for r in rleads if r.get("emails_list")),
                "phone_ready": sum(1 for r in rleads if r.get("phone")),
                "segments": [
                    {"id": s["id"], "name": s["name"], "tier": s["tier"], "recommended_rack": s["recommended_rack"]}
                    for s in racks_scraper.RACK_SEGMENTS
                ],
                "leads": rleads,
            })
            return

        if path == "/api/racks/export/excel":
            with RACKS_LOCK:
                rleads = racks_scraper.load_racks_master()
                racks_scraper.export_racks_all(rleads)
            self.send_file(racks_scraper.RACKS_OUTPUT / "racks_leads.xlsx", as_attachment=True)
            return

        if path.startswith("/api/racks/export/csv/"):
            kind = path.rsplit("/", 1)[-1]
            with RACKS_LOCK:
                rleads = racks_scraper.load_racks_master()
                racks_scraper.export_racks_all(rleads)
            mp = {
                "email": racks_scraper.RACKS_OUTPUT / "racks_has_email.csv",
                "phone": racks_scraper.RACKS_OUTPUT / "racks_phone_only.csv",
                "all": racks_scraper.RACKS_OUTPUT / "racks_all.csv",
            }
            self.send_file(mp.get(kind, racks_scraper.RACKS_OUTPUT / "racks_all.csv"), as_attachment=True)
            return

        if path == "/api/scan/stream":
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            q = SCANNER.subscribe()
            try:
                init_payload = json.dumps(SCANNER.status, ensure_ascii=False)
                self.wfile.write(f"event: status\ndata: {init_payload}\n\n".encode("utf-8"))
                self.wfile.flush()
                while True:
                    try:
                        msg = q.get(timeout=15)
                        payload = json.dumps(msg["data"], ensure_ascii=False)
                        self.wfile.write(f"event: {msg['event']}\ndata: {payload}\n\n".encode("utf-8"))
                        self.wfile.flush()
                    except queue.Empty:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                SCANNER.unsubscribe(q)
            return

        if path == "/api/cloud_sync":
            st_file = BASE_DIR / "data" / "cloud_state.json"
            state = {"crm_main": {}, "crm_racks": {}, "views_main": {}, "views_racks": {}, "events": [], "updated_at": None}
            if st_file.exists():
                try:
                    state.update(json.loads(st_file.read_text(encoding="utf-8")))
                except Exception:
                    pass
            state["events"] = list(reversed(state.get("events") or []))
            state["ok"] = True
            self.send_json(state)
            return

        if path == "/api/export/excel":
            months = max(1, min(24, int((qs.get("months") or ["6"])[0])))
            with MASTER_LOCK:
                leads = process_leads.load_master()
                if leads:
                    merged, _, _ = process_leads.merge_leads(leads, [], lookback_months=months)
                    process_leads.export_all(merged, lookback_months=months)
            self.send_file(OUTPUT_DIR / "leads.xlsx", as_attachment=True)
            return

        if path == "/api/export/visual":
            months = max(1, min(24, int((qs.get("months") or ["6"])[0])))
            download = (qs.get("download") or ["0"])[0] == "1"
            with MASTER_LOCK:
                leads = process_leads.load_master()
                merged, _, _ = process_leads.merge_leads(leads, [], lookback_months=months)
                out_html = OUTPUT_DIR / "leads_visual_report.html"
                export_visual_report.generate_visual_report(merged, out_html, lookback_months=months)
            self.send_file(out_html, as_attachment=download)
            return

        if path.startswith("/api/export/csv/"):
            kind = path.rsplit("/", 1)[-1]
            months = max(1, min(24, int((qs.get("months") or ["6"])[0])))
            with MASTER_LOCK:
                leads = process_leads.load_master()
                if leads:
                    merged, _, _ = process_leads.merge_leads(leads, [], lookback_months=months)
                    process_leads.export_all(merged, lookback_months=months)
            mapping = {
                "new": OUTPUT_DIR / f"new_last_{months}_months.csv",
                "email": OUTPUT_DIR / "has_email.csv",
                "phone": OUTPUT_DIR / "phone_only_no_website.csv",
                "all": OUTPUT_DIR / "all_leads.csv",
            }
            target = mapping.get(kind)
            if not target:
                self.send_json({"error": "Unknown CSV export type"}, status=404)
                return
            self.send_file(target, as_attachment=True)
            return

        self.send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0") or 0)
        raw_body = self.rfile.read(length) if length > 0 else b"{}"
        try:
            body = json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError:
            body = {}

        if parsed.path in ("/api/cloud_sync", "/api/track"):
            st_file = BASE_DIR / "data" / "cloud_state.json"
            state = {"crm_main": {}, "crm_racks": {}, "views_main": {}, "views_racks": {}, "events": [], "updated_at": None}
            if st_file.exists():
                try:
                    state.update(json.loads(st_file.read_text(encoding="utf-8")))
                except Exception:
                    pass
            now_iso = datetime.now(timezone.utc).isoformat()
            if parsed.path == "/api/track":
                if body.get("preview_admin") in ("1", True):
                    self.send_json({"ok": True, "skipped": "admin_preview"})
                    return
                scope = "racks" if body.get("scope") == "racks" else "main"
                key = str(body.get("key") or body.get("ref") or "").strip()
                bname = str(body.get("business_name") or key or "Prospect").strip()
                action = str(body.get("action") or ("rack_view" if scope == "racks" else "demo_view"))
                if key:
                    bucket = state["views_racks"] if scope == "racks" else state["views_main"]
                    cur = bucket.get(key) or {"count": 0, "pdf_clicks": 0, "cta_clicks": 0, "first_at": now_iso}
                    if action == "rack_pdf_download":
                        cur["pdf_clicks"] = int(cur.get("pdf_clicks") or 0) + 1
                    elif action == "demo_cta_click":
                        cur["cta_clicks"] = int(cur.get("cta_clicks") or 0) + 1
                    else:
                        cur["count"] = int(cur.get("count") or 0) + 1
                    cur.update({"last_at": now_iso, "last_action": action, "business_name": bname, "last_device": "Local"})
                    bucket[key] = cur
                    state["events"].append({"ts": now_iso, "scope": scope, "key": key, "business_name": bname, "action": action, "device": "Local"})
                    state["events"] = state["events"][-160:]
            else:
                if body.get("type") == "crm_bulk":
                    state["crm_main"].update(body.get("crm_main") or {})
                    state["crm_racks"].update(body.get("crm_racks") or {})
                elif body.get("type") == "clear_events":
                    state["events"], state["views_main"], state["views_racks"] = [], {}, {}
                else:
                    scope = "racks" if body.get("scope") == "racks" else "main"
                    key = str(body.get("key") or body.get("place_id") or body.get("business_name") or "").strip()
                    if key:
                        tgt = state["crm_racks"] if scope == "racks" else state["crm_main"]
                        tgt[key] = {**(tgt.get(key) or {}), **(body.get("patch") or {}), "updated_at": now_iso}
            state["updated_at"] = now_iso
            st_file.parent.mkdir(parents=True, exist_ok=True)
            st_file.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
            self.send_json({"ok": True})
            return

        if parsed.path == "/api/scan/start":
            ok, message = SCANNER.start_scan(body)
            self.send_json({"ok": ok, "message": message, "status": SCANNER.status}, status=200 if ok else 409)
            return

        if parsed.path == "/api/scan/stop":
            SCANNER.stop_scan()
            self.send_json({"ok": True, "message": "Stop requested."})
            return

        if parsed.path == "/api/audit/run":
            months = max(1, min(24, int(body.get("months", 6))))
            ok, message = SCANNER.start_audit(months=months)
            self.send_json({"ok": ok, "message": message, "status": SCANNER.status}, status=200 if ok else 409)
            return

        if parsed.path == "/api/osm/scan":
            months = max(1, min(24, int(body.get("months", 6))))
            cats = body.get("categories") or []
            radius_km = max(1.0, min(25.0, float(body.get("radius_km", 6.0))))
            lat = body.get("geo_lat")
            lng = body.get("geo_lng")
            city = str(body.get("city") or "").strip()
            if (lat is None or lng is None) and city:
                coords = osm_scraper.CITY_COORDS.get(city.lower())
                if coords:
                    lat, lng = coords
            if lat is None or lng is None:
                lat, lng, city = 30.0150, 31.4300, city or "New Cairo"
            try:
                with MASTER_LOCK:
                    stats = osm_scraper.run_osm_sweep(
                        lat=float(lat),
                        lng=float(lng),
                        radius_km=radius_km,
                        categories=cats,
                        label=city or f"{float(lat):.3f},{float(lng):.3f}",
                        lookback_months=months,
                        limit=int(body.get("limit", 350)),
                        run_audit=bool(body.get("auto_audit", True)),
                    )
                self.send_json({"ok": True, "message": f"OSM sweep added {stats.get('added', 0)} new businesses!", "stats": stats})
            except Exception as exc:
                self.send_json({"ok": False, "message": str(exc)}, status=500)
            return

        if parsed.path == "/api/leads/crm":
            ok, message, lead = update_lead_crm(body)
            self.send_json({"ok": ok, "message": message, "lead": lead}, status=200 if ok else 400)
            return

        if parsed.path == "/api/racks/crm":
            pid = str(body.get("place_id") or "").strip()
            bname = str(body.get("business_name") or "").strip()
            status = body.get("crm_status")
            notes = body.get("notes")
            with RACKS_LOCK:
                rleads = racks_scraper.load_racks_master()
                target = next((r for r in rleads if (pid and r.get("place_id") == pid) or (bname and r.get("business_name") == bname)), None)
                if not target:
                    self.send_json({"ok": False, "message": "Rack lead not found"}, status=404)
                    return
                if status in VALID_CRM_STATUSES:
                    target["crm_status"] = status
                if notes is not None:
                    target["notes"] = str(notes).strip()
                racks_scraper.export_racks_all(rleads)
            self.send_json({"ok": True, "message": "Saved", "lead": target})
            return

        if parsed.path == "/api/racks/scan":
            city = str(body.get("city") or "Cairo Egypt").strip()
            depth = max(1, min(5, int(body.get("depth", 1))))
            seg_ids = set(body.get("segments") or [])
            inc_ar = bool(body.get("include_arabic", True))
            queries: list[tuple[str, str]] = []
            for seg in racks_scraper.RACK_SEGMENTS:
                if seg_ids and seg["id"] not in seg_ids:
                    continue
                queries.append((f"{seg['terms_en'][0]} {city}", "en"))
                if inc_ar and seg.get("terms_ar"):
                    city_ar = "القاهرة" if "cairo" in city.lower() else city
                    queries.append((f"{seg['terms_ar'][0]} {city_ar}", "ar"))
            if not queries:
                self.send_json({"ok": False, "message": "Select at least one segment."}, status=400)
                return

            def _worker() -> None:
                with RACKS_LOCK:
                    racks_scraper.scrape_gmaps_queries(queries, depth=depth, extract_emails=True, run_audit=True)

            threading.Thread(target=_worker, daemon=True).start()
            self.send_json({"ok": True, "message": f"Started isolated Server Racks scan ({len(queries)} queries in {city}). Refresh in ~1-2 min!"})
            return

        if parsed.path == "/api/reprocess":
            months = max(1, min(24, int(body.get("months", 6))))
            raw_files = sorted(
                p
                for p in RAW_DIR.iterdir()
                if p.suffix.lower() in {".json", ".jsonl", ".csv"}
                and not p.name.endswith(".resume.json")
            ) if RAW_DIR.exists() else []
            with MASTER_LOCK:
                stats = process_leads.process_files(raw_files, rebuild=True, lookback_months=months)
            self.send_json({"ok": True, "stats": stats})
            return

        self.send_json({"error": "Not found"}, status=404)


def main() -> None:
    parser = argparse.ArgumentParser(description="Start LeadPulse Studio web application.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), AppHandler)
    print(f"LeadPulse Studio running at http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
