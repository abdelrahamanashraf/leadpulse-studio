#!/usr/bin/env python3
"""LeadPulse Studio — Local visual web app for discovering businesses newer than
6 months across all categories and exporting animated HTML reports + Excel workbooks.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import queue
import subprocess
import sys
import tempfile
import threading
import time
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
import process_leads  # noqa: E402
import export_visual_report  # noqa: E402

CATEGORY_CATALOG: list[dict[str, Any]] = [
    {"id": "healthcare", "name": "Healthcare & Clinics", "icon": "🏥", "terms": ["dental clinic", "dermatology clinic", "medical clinic", "physiotherapy clinic"]},
    {"id": "real_estate", "name": "Real Estate", "icon": "🏢", "terms": ["real estate agency", "real estate broker", "property management"]},
    {"id": "food", "name": "Food & Beverage", "icon": "🍽️", "terms": ["restaurant", "specialty coffee shop", "bakery"]},
    {"id": "fitness", "name": "Fitness & Wellness", "icon": "💪", "terms": ["gym fitness center", "pilates studio", "wellness center"]},
    {"id": "beauty", "name": "Beauty & Salons", "icon": "✂️", "terms": ["beauty salon", "barber shop", "spa"]},
    {"id": "auto", "name": "Auto & Transport", "icon": "🚗", "terms": ["car service center", "car detailing", "auto repair"]},
    {"id": "retail", "name": "Retail & Boutiques", "icon": "🛍️", "terms": ["clothing boutique", "furniture store", "home decor shop"]},
    {"id": "education", "name": "Education & Training", "icon": "🎓", "terms": ["training center", "nursery", "language academy"]},
    {"id": "tech", "name": "Tech & Agencies", "icon": "💻", "terms": ["marketing agency", "software company", "creative studio"]},
    {"id": "hospitality", "name": "Hospitality & Hotels", "icon": "🏨", "terms": ["boutique hotel", "travel agency", "serviced apartments"]},
    {"id": "professional", "name": "Professional Services", "icon": "⚖️", "terms": ["law firm", "accounting firm", "business consultancy"]},
    {"id": "home", "name": "Home & Construction", "icon": "🏗️", "terms": ["interior design studio", "contracting company", "cleaning service"]},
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
]


class ScanManager:
    """Runs multi-category scraping jobs in the background and streams SSE updates."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.running = False
        self.stop_requested = False
        self.current_proc: subprocess.Popen | None = None
        self.status: dict[str, Any] = {
            "running": False,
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
        q: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=100)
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
                return False, "A scan is already running."

            cat_ids = payload.get("categories") or []
            locations = [loc.strip() for loc in (payload.get("locations") or []) if str(loc).strip()]
            custom_queries = [q.strip() for q in (payload.get("custom_queries") or []) if str(q).strip()]
            terms_per_cat = max(1, min(4, int(payload.get("terms_per_category", 1))))
            depth = max(1, min(10, int(payload.get("depth", 2))))
            months = max(1, min(24, int(payload.get("months", 6))))
            extract_emails = bool(payload.get("extract_emails", True))
            extra_reviews = bool(payload.get("extra_reviews", True))

            queries: list[str] = []
            if cat_ids and locations:
                cat_map = {c["id"]: c for c in CATEGORY_CATALOG}
                for cid in cat_ids:
                    cat = cat_map.get(cid)
                    if not cat:
                        continue
                    for term in cat["terms"][:terms_per_cat]:
                        for loc in locations:
                            queries.append(f"{term} {loc}")
            queries.extend(custom_queries)

            # Deduplicate query list while preserving order
            seen = set()
            unique_queries = []
            for q in queries:
                ql = q.lower()
                if ql not in seen:
                    seen.add(ql)
                    unique_queries.append(q)

            if not unique_queries:
                return False, "Select at least one category + location, or enter a custom query."

            self.running = True
            self.stop_requested = False
            self.status = {
                "running": True,
                "completed_queries": 0,
                "total_queries": len(unique_queries),
                "current_query": unique_queries[0],
                "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "last_finished_at": self.status.get("last_finished_at"),
                "added_this_run": 0,
                "new_6m_this_run": 0,
                "last_error": "",
            }

        t = threading.Thread(
            target=self._run_worker,
            args=(unique_queries, depth, months, extract_emails, extra_reviews),
            daemon=True,
        )
        t.start()
        return True, f"Started scan for {len(unique_queries)} queries."

    def stop_scan(self) -> None:
        with self._lock:
            self.stop_requested = True
            if self.current_proc and self.current_proc.poll() is None:
                try:
                    self.current_proc.terminate()
                except OSError:
                    pass
        self.broadcast("log", {"message": "Stop requested — finishing cleanly..."})

    def _run_worker(
        self,
        queries: list[str],
        depth: int,
        months: int,
        extract_emails: bool,
        extra_reviews: bool,
    ) -> None:
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        self.broadcast("status", dict(self.status))

        try:
            for idx, query in enumerate(queries):
                if self.stop_requested:
                    break

                with self._lock:
                    self.status["current_query"] = query
                    self.status["completed_queries"] = idx
                self.broadcast("status", dict(self.status))
                self.broadcast("log", {"message": f"[{idx + 1}/{len(queries)}] Scanning: {query}"})

                ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
                slug = "".join(ch if ch.isalnum() else "_" for ch in query.lower()).strip("_")[:55]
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
                    "en",
                    "-exit-on-inactivity",
                    "2m",
                ]
                if extract_emails:
                    cmd.append("-email")
                if extra_reviews:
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
                for line in proc.stdout:
                    low = line.lower()
                    if "places found" in low or "processing email" in low or "error" in low:
                        self.broadcast("log", {"message": line.strip()[:180]})
                proc.wait()

                try:
                    input_path.unlink(missing_ok=True)
                except OSError:
                    pass

                if out_path.exists() and out_path.stat().st_size > 0:
                    stats = process_leads.process_files(
                        [out_path], default_query=query, lookback_months=months
                    )
                    with self._lock:
                        self.status["added_this_run"] += stats.get("added", 0)
                        self.status["new_6m_this_run"] = stats.get("new_last_6m", 0)
                        self.status["completed_queries"] = idx + 1
                    self.broadcast(
                        "progress",
                        {
                            "query": query,
                            "stats": stats,
                            "status": dict(self.status),
                        },
                    )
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
                self.status["current_query"] = ""
                self.status["last_finished_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            self.broadcast("done", dict(self.status))


SCANNER = ScanManager()


def build_leads_response(months: int) -> dict[str, Any]:
    leads = process_leads.load_master()
    # Re-evaluate freshness dynamically for the requested lookback window
    evaluated = []
    for rec in leads:
        r = dict(rec)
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
        r["category_group"] = r.get("category_group") or process_leads.classify_category_group(
            r.get("category", ""), r.get("query", "")
        )
        evaluated.append(r)

    evaluated.sort(
        key=lambda r: (
            0 if r.get("is_new_6m") else 1,
            -int(r.get("freshness_score", 0)),
            0 if not r.get("website") else 1,
            r.get("business_name", "").lower(),
        )
    )

    return {
        "months": months,
        "total": len(evaluated),
        "new_count": sum(1 for r in evaluated if r.get("is_new_6m")),
        "email_count": sum(1 for r in evaluated if r.get("emails_list")),
        "hot_no_website": sum(1 for r in evaluated if r.get("lead_segment") == "Phone Only - No Website (Hot)"),
        "scan_status": dict(SCANNER.status),
        "leads": evaluated,
    }


class AppHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return  # Keep terminal output quiet

    def send_json(self, obj: Any, status: int = 200) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(raw)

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

        if path == "/api/health":
            self.send_json({"ok": True, "running": SCANNER.running})
            return

        if path == "/api/categories":
            self.send_json({"categories": CATEGORY_CATALOG, "default_locations": DEFAULT_LOCATIONS})
            return

        if path == "/api/leads":
            months = max(1, min(24, int((qs.get("months") or ["6"])[0])))
            self.send_json(build_leads_response(months))
            return

        if path == "/api/scan/stream":
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            q = SCANNER.subscribe()
            try:
                # Send initial status immediately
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

        if path == "/api/export/excel":
            months = max(1, min(24, int((qs.get("months") or ["6"])[0])))
            leads = process_leads.load_master()
            if leads:
                merged, _, _ = process_leads.merge_leads(leads, [], lookback_months=months)
                process_leads.export_all(merged, lookback_months=months)
            self.send_file(OUTPUT_DIR / "leads.xlsx", as_attachment=True)
            return

        if path == "/api/export/visual":
            months = max(1, min(24, int((qs.get("months") or ["6"])[0])))
            download = (qs.get("download") or ["0"])[0] == "1"
            leads = process_leads.load_master()
            merged, _, _ = process_leads.merge_leads(leads, [], lookback_months=months)
            out_html = OUTPUT_DIR / "leads_visual_report.html"
            export_visual_report.generate_visual_report(merged, out_html, lookback_months=months)
            self.send_file(out_html, as_attachment=download)
            return

        if path.startswith("/api/export/csv/"):
            kind = path.rsplit("/", 1)[-1]
            months = max(1, min(24, int((qs.get("months") or ["6"])[0])))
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

        if parsed.path == "/api/scan/start":
            ok, message = SCANNER.start_scan(body)
            self.send_json({"ok": ok, "message": message, "status": SCANNER.status}, status=200 if ok else 409)
            return

        if parsed.path == "/api/scan/stop":
            SCANNER.stop_scan()
            self.send_json({"ok": True, "message": "Stop requested."})
            return

        if parsed.path == "/api/reprocess":
            months = max(1, min(24, int(body.get("months", 6))))
            raw_files = sorted(
                p for p in RAW_DIR.iterdir() if p.suffix.lower() in {".json", ".jsonl", ".csv"}
            ) if RAW_DIR.exists() else []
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
