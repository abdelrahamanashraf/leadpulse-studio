#!/usr/bin/env python3
"""Daily lead generation pipeline runner for gosom/google-maps-scraper.

Rotates through queries.txt (1 query/day by default), runs gosom/google-maps-scraper
with built-in email extraction, deduplicates against previous runs, and exports:
  - output/leads.xlsx  ("Has Email" + "Phone Only - No Website" + "Summary")
  - output/has_email.csv
  - output/phone_only_no_website.csv
  - output/all_leads.csv
"""

from __future__ import annotations

import argparse
import fcntl
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BIN_PATH = BASE_DIR / "bin" / "google-maps-scraper"
CONFIG_PATH = BASE_DIR / "config.json"
QUERIES_PATH = BASE_DIR / "queries.txt"
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
STATE_PATH = DATA_DIR / "state.json"
LOCK_PATH = DATA_DIR / ".run.lock"
LOGS_DIR = BASE_DIR / "logs"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import process_leads  # noqa: E402


def load_config() -> dict:
    defaults = {
        "queries_per_day": 1,
        "depth": 5,
        "concurrency": 2,
        "lang": "en",
        "extract_emails": True,
        "extra_reviews": True,
        "lookback_months": 6,
        "exit_on_inactivity": "3m",
        "wrap_around": True,
    }
    if CONFIG_PATH.exists():
        user_cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        defaults.update(user_cfg)
    return defaults


def load_queries() -> list[str]:
    if not QUERIES_PATH.exists():
        return []
    queries: list[str] = []
    for line in QUERIES_PATH.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            queries.append(stripped)
    return queries


def load_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"next_index": 0, "runs": []}


def save_state(state: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    return slug[:60] or "query"


def run_single_query(
    query: str,
    depth: int,
    concurrency: int,
    lang: str,
    extract_emails: bool,
    extra_reviews: bool,
    exit_on_inactivity: str,
    log_file: Path,
) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    out_path = RAW_DIR / f"{ts}__{slugify(query)}.jsonl"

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
        str(concurrency),
        "-lang",
        lang,
        "-exit-on-inactivity",
        exit_on_inactivity,
    ]
    if extract_emails:
        cmd.append("-email")
    if extra_reviews:
        cmd.append("-extra-reviews")

    msg = f"[{datetime.now().isoformat(timespec='seconds')}] Running query: {query!r} (depth={depth}, c={concurrency}, email={extract_emails}, extra_reviews={extra_reviews})\n"
    print(msg, end="", flush=True)
    with log_file.open("a", encoding="utf-8") as lf:
        lf.write(msg)
        lf.flush()
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            cwd=str(BASE_DIR),
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            lf.write(line)
            lf.flush()
            # Echo progress lines to console without flooding
            if any(k in line.lower() for k in ("error", "warn", "info", "finished", "scrape", "install", "playwright")):
                print(line, end="", flush=True)
        returncode = proc.wait()

    try:
        input_path.unlink(missing_ok=True)
    except OSError:
        pass

    if returncode != 0 and (not out_path.exists() or out_path.stat().st_size == 0):
        raise RuntimeError(f"google-maps-scraper exited with code {returncode}. See log: {log_file}")

    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Run daily Google Maps lead generation pipeline.")
    parser.add_argument(
        "--query",
        action="append",
        help="Run specific ad-hoc query (can be passed multiple times). Does not advance daily rotation.",
    )
    parser.add_argument("--depth", type=int, help="Override scroll depth from config.json.")
    parser.add_argument("--concurrency", type=int, help="Override concurrency from config.json.")
    parser.add_argument("--no-email", action="store_true", help="Disable website email extraction for this run.")
    parser.add_argument("--no-extra-reviews", action="store_true", help="Skip deep review history check (-extra-reviews).")
    parser.add_argument("--months", type=int, help="Lookback window in months for new-business detection (default: 6).")
    parser.add_argument("--dry-run", action="store_true", help="Print today's scheduled query and exit.")
    parser.add_argument(
        "--reprocess",
        action="store_true",
        help="Rebuild Excel and CSV exports from all saved raw files without scraping.",
    )
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    if args.reprocess:
        raw_files = sorted(
            p
            for p in RAW_DIR.iterdir()
            if p.suffix.lower() in {".json", ".jsonl", ".csv"}
            and not p.name.endswith(".resume.json")
        ) if RAW_DIR.exists() else []
        stats = process_leads.process_files(raw_files, rebuild=True)
        print("Reprocessed exports:", json.dumps(stats, indent=2))
        return 0

    if not BIN_PATH.exists():
        print(f"ERROR: Scraper binary not found at {BIN_PATH}", file=sys.stderr)
        return 1

    cfg = load_config()
    depth = args.depth if args.depth is not None else int(cfg["depth"])
    concurrency = args.concurrency if args.concurrency is not None else int(cfg["concurrency"])
    extract_emails = False if args.no_email else bool(cfg["extract_emails"])
    extra_reviews = False if args.no_extra_reviews else bool(cfg.get("extra_reviews", True))
    lookback_months = args.months if args.months is not None else int(cfg.get("lookback_months", 6))

    # Prevent overlapping cron runs
    lock_fd = LOCK_PATH.open("w")
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("Another pipeline run is already in progress. Exiting.", file=sys.stderr)
        return 0

    try:
        state = load_state()
        ad_hoc = bool(args.query)

        if ad_hoc:
            selected_queries = list(args.query)
        else:
            all_queries = load_queries()
            if not all_queries:
                print(f"No queries found in {QUERIES_PATH}. Add at least one query.", file=sys.stderr)
                return 1
            idx = int(state.get("next_index", 0))
            if idx >= len(all_queries):
                if cfg.get("wrap_around", True):
                    idx = 0
                else:
                    print("All queries in queries.txt have been completed and wrap_around is false.")
                    return 0
            count = max(1, int(cfg.get("queries_per_day", 1)))
            selected_queries = []
            for offset in range(count):
                q_idx = idx + offset
                if q_idx < len(all_queries):
                    selected_queries.append(all_queries[q_idx])
                elif cfg.get("wrap_around", True):
                    selected_queries.append(all_queries[q_idx % len(all_queries)])
            next_index = (idx + len(selected_queries)) % len(all_queries) if cfg.get("wrap_around", True) else idx + len(selected_queries)

        if args.dry_run:
            print("Dry run — would scrape:")
            for q in selected_queries:
                print(f"  - {q} (depth={depth}, c={concurrency}, email={extract_emails})")
            return 0

        log_file = LOGS_DIR / f"daily_{datetime.now().strftime('%Y-%m-%d')}.log"
        last_stats: dict[str, int] = {}

        for query in selected_queries:
            raw_file = run_single_query(
                query=query,
                depth=depth,
                concurrency=concurrency,
                lang=str(cfg["lang"]),
                extract_emails=extract_emails,
                extra_reviews=extra_reviews,
                exit_on_inactivity=str(cfg["exit_on_inactivity"]),
                log_file=log_file,
            )
            stats = process_leads.process_files(
                [raw_file], default_query=query, lookback_months=lookback_months
            )
            last_stats = stats
            summary_line = (
                f"[{datetime.now().isoformat(timespec='seconds')}] Query={query!r} | "
                f"scraped={stats['raw_loaded']} added={stats['added']} dupes={stats['duplicates_skipped']} | "
                f"total_unique={stats['total_unique']} new_6m={stats['new_last_6m']} has_email={stats['has_email']} "
                f"phone_only={stats['phone_only']} (no_website_hot={stats['no_website_hot']})\n"
            )
            print(summary_line, end="", flush=True)
            with log_file.open("a", encoding="utf-8") as lf:
                lf.write(summary_line)

            state.setdefault("runs", []).append(
                {
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "query": query,
                    "ad_hoc": ad_hoc,
                    "raw_file": str(raw_file.relative_to(BASE_DIR)),
                    "scraped": stats["raw_loaded"],
                    "added": stats["added"],
                    "total_unique": stats["total_unique"],
                }
            )
            # Keep last 200 run records
            state["runs"] = state["runs"][-200:]

        if not ad_hoc:
            state["next_index"] = next_index
        save_state(state)

        print("\nDone! Updated outputs:")
        print(f"  Excel:         {BASE_DIR / 'output' / 'leads.xlsx'}")
        print(f"  Visual Report: {BASE_DIR / 'output' / 'leads_visual_report.html'}")
        print(f"  New <= {lookback_months}m CSV: {BASE_DIR / 'output' / f'new_last_{lookback_months}_months.csv'}")
        print(f"  Has Email:     {BASE_DIR / 'output' / 'has_email.csv'}")
        print(f"  Phone Only:    {BASE_DIR / 'output' / 'phone_only_no_website.csv'}")
        if last_stats:
            print(f"  Totals:        {last_stats['total_unique']} unique ({last_stats['new_last_6m']} new <= {lookback_months}m, {last_stats['has_email']} with email, {last_stats['phone_only']} phone-only / {last_stats['no_website_hot']} no-website hot)")
        return 0
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        lock_fd.close()


if __name__ == "__main__":
    raise SystemExit(main())
