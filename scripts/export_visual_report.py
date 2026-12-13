#!/usr/bin/env python3
"""Generate a standalone, smooth iOS Liquid Glass visual report from deduplicated leads.

Outputs:
  - output/leads_visual_report.html

Features:
  - Authentic Apple iOS Liquid Glass aesthetic (Light & Dark Glass appearance toggle)
  - Zero external CDN dependencies (works offline anywhere)
  - Spring-animated segmented controls, count-up KPIs, capsule category bars, Apple Activity-style ring chart
  - Interactive geo pin map with soft pulsing new-business markers
  - Live filters, search, one-click Copy Email / Phone, WhatsApp, CSV export, and Showcase slide mode
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def generate_visual_report(
    leads: list[dict[str, Any]],
    output_path: Path,
    lookback_months: int = 6,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).strftime("%b %d, %Y · %H:%M UTC")

    payload = []
    for r in leads:
        payload.append(
            {
                "name": r.get("business_name", ""),
                "category": r.get("category", ""),
                "group": r.get("category_group", "Other Local Business"),
                "segment": r.get("lead_segment", ""),
                "emails": r.get("emails_list", []),
                "phone": r.get("phone", ""),
                "phone_norm": r.get("phone_norm", ""),
                "website": r.get("website", ""),
                "rating": r.get("rating", ""),
                "reviews": r.get("review_count", 0) if isinstance(r.get("review_count"), int) else 0,
                "address": r.get("address", ""),
                "query": r.get("query", ""),
                "maps_link": r.get("maps_link", ""),
                "is_new": bool(r.get("is_new_6m", False)),
                "freshness_status": r.get("freshness_status", "Unverified"),
                "freshness_score": r.get("freshness_score", 0),
                "freshness_reason": r.get("freshness_reason", ""),
                "website_type": r.get("website_type", "None"),
                "website_audit_status": r.get("website_audit_status", "Not Audited"),
                "website_issues": r.get("website_issues", []),
                "website_tech": r.get("website_tech", ""),
                "opportunity_score": r.get("opportunity_score", 50),
                "pitch_angle": r.get("pitch_angle", ""),
                "crm_status": r.get("crm_status", "New"),
                "lat": r.get("latitude"),
                "lng": r.get("longitude"),
            }
        )

    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>LeadPulse — Visual Report (Last {lookback_months} Months)</title>
<style>
  :root {{
    --font: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Helvetica Neue", system-ui, sans-serif;
    --spring: cubic-bezier(0.32, 0.72, 0, 1);
    --ease: cubic-bezier(0.22, 1, 0.36, 1);

    --bg-base: #eef2f7;
    --orb-1: rgba(125, 185, 255, 0.42);
    --orb-2: rgba(184, 169, 255, 0.34);
    --orb-3: rgba(132, 232, 200, 0.30);
    --orb-4: rgba(255, 210, 178, 0.28);

    --glass: rgba(255, 255, 255, 0.58);
    --glass-strong: rgba(255, 255, 255, 0.80);
    --glass-subtle: rgba(255, 255, 255, 0.38);
    --glass-border: rgba(255, 255, 255, 0.78);
    --hairline: rgba(15, 23, 42, 0.08);
    --shadow: 0 12px 36px rgba(15, 23, 42, 0.07), 0 2px 8px rgba(15, 23, 42, 0.04), inset 0 1px 0 rgba(255, 255, 255, 0.92);
    --shadow-hover: 0 18px 44px rgba(15, 23, 42, 0.10), inset 0 1px 0 rgba(255, 255, 255, 0.98);

    --ink: #1d1d1f;
    --ink-2: #515154;
    --ink-3: #86868b;
    --seg-bg: rgba(118, 118, 128, 0.12);
    --seg-thumb: rgba(255, 255, 255, 0.92);
    --seg-shadow: 0 3px 10px rgba(0, 0, 0, 0.09), 0 1px 2px rgba(0, 0, 0, 0.06);

    --blue: #007aff;
    --blue-soft: rgba(0, 122, 255, 0.12);
    --green: #34c759;
    --green-soft: rgba(52, 199, 89, 0.14);
    --orange: #ff9500;
    --orange-soft: rgba(255, 149, 0, 0.14);
    --indigo: #5856d6;
    --indigo-soft: rgba(88, 86, 214, 0.12);
  }}

  [data-theme="dark"] {{
    --bg-base: #0c0e14;
    --orb-1: rgba(30, 90, 180, 0.34);
    --orb-2: rgba(88, 70, 175, 0.28);
    --orb-3: rgba(24, 130, 115, 0.24);
    --orb-4: rgba(140, 82, 58, 0.18);

    --glass: rgba(30, 32, 40, 0.58);
    --glass-strong: rgba(38, 40, 50, 0.80);
    --glass-subtle: rgba(255, 255, 255, 0.05);
    --glass-border: rgba(255, 255, 255, 0.14);
    --hairline: rgba(255, 255, 255, 0.09);
    --shadow: 0 16px 44px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.14);
    --shadow-hover: 0 22px 54px rgba(0, 0, 0, 0.52), inset 0 1px 0 rgba(255, 255, 255, 0.20);

    --ink: #f5f5f7;
    --ink-2: #aeaeb2;
    --ink-3: #8e8e93;
    --seg-bg: rgba(255, 255, 255, 0.08);
    --seg-thumb: rgba(255, 255, 255, 0.18);
    --seg-shadow: 0 3px 10px rgba(0, 0, 0, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.2);

    --blue: #0a84ff;
    --blue-soft: rgba(10, 132, 255, 0.2);
    --green: #30d158;
    --green-soft: rgba(48, 209, 88, 0.2);
    --orange: #ff9f0a;
    --orange-soft: rgba(255, 159, 10, 0.2);
    --indigo: #5e5ce6;
    --indigo-soft: rgba(94, 92, 230, 0.2);
  }}

  * {{ box-sizing: border-box; margin: 0; padding: 0; -webkit-font-smoothing: antialiased; }}
  body {{
    font-family: var(--font); background: var(--bg-base); color: var(--ink);
    min-height: 100vh; overflow-x: hidden;
    transition: background-color 0.5s var(--ease), color 0.35s var(--ease);
  }}

  .wallpaper {{ position: fixed; inset: 0; z-index: 0; pointer-events: none; overflow: hidden; }}
  .orb {{ position: absolute; border-radius: 50%; filter: blur(95px); animation: drift 24s ease-in-out infinite alternate; }}
  .orb-1 {{ width: 58vw; height: 58vw; top: -20vw; left: -12vw; background: var(--orb-1); }}
  .orb-2 {{ width: 52vw; height: 52vw; top: -12vw; right: -14vw; background: var(--orb-2); animation-delay: -6s; }}
  .orb-3 {{ width: 48vw; height: 48vw; bottom: -18vw; left: 18vw; background: var(--orb-3); animation-delay: -11s; }}
  .orb-4 {{ width: 42vw; height: 42vw; bottom: -10vw; right: 4vw; background: var(--orb-4); animation-delay: -4s; }}

  @keyframes drift {{
    0% {{ transform: translate3d(0, 0, 0) scale(1); }}
    50% {{ transform: translate3d(26px, -20px, 0) scale(1.05); }}
    100% {{ transform: translate3d(-20px, 16px, 0) scale(0.97); }}
  }}
  @keyframes fadeSlide {{
    from {{ opacity: 0; transform: translateY(12px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}
  @keyframes pulseSoft {{
    0% {{ transform: scale(0.9); opacity: 0.75; }}
    70% {{ transform: scale(2.4); opacity: 0; }}
    100% {{ opacity: 0; }}
  }}

  .glass {{
    background: var(--glass); backdrop-filter: blur(28px) saturate(185%);
    -webkit-backdrop-filter: blur(28px) saturate(185%);
    border: 1px solid var(--glass-border); box-shadow: var(--shadow);
    transition: transform 0.35s var(--spring), box-shadow 0.35s var(--ease), background-color 0.35s var(--ease);
  }}
  .glass-strong {{
    background: var(--glass-strong); backdrop-filter: blur(36px) saturate(200%);
    -webkit-backdrop-filter: blur(36px) saturate(200%);
    border: 1px solid var(--glass-border); box-shadow: var(--shadow);
  }}

  .wrap {{ position: relative; z-index: 1; max-width: 1280px; margin: 0 auto; padding: 18px 22px 84px; }}

  .nav-wrap {{ position: sticky; top: 14px; z-index: 40; margin-bottom: 22px; }}
  .navbar {{
    display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap;
    padding: 10px 14px 10px 16px; border-radius: 999px;
  }}
  .brand {{ display: flex; align-items: center; gap: 11px; }}
  .app-mark {{
    width: 34px; height: 34px; border-radius: 10px;
    background: linear-gradient(145deg, var(--blue), #5ac8fa);
    display: grid; place-items: center; color: #fff;
    box-shadow: 0 4px 12px rgba(0, 122, 255, 0.28), inset 0 1px 0 rgba(255,255,255,0.45);
  }}
  .app-title {{ font-size: 1.02rem; font-weight: 650; letter-spacing: -0.02em; }}
  .app-sub {{ font-size: 0.77rem; color: var(--ink-3); }}

  .nav-actions {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
  .ios-btn {{
    appearance: none; font-family: inherit; font-size: 0.83rem; font-weight: 580;
    color: var(--ink); background: var(--glass-subtle); border: 1px solid var(--glass-border);
    border-radius: 999px; padding: 8px 14px; cursor: pointer;
    display: inline-flex; align-items: center; gap: 6px;
    transition: transform 0.22s var(--spring), background-color 0.2s ease;
  }}
  .ios-btn:hover {{ background: var(--glass-strong); }}
  .ios-btn:active {{ transform: scale(0.96); }}
  .ios-btn-icon {{ width: 36px; height: 36px; padding: 0; justify-content: center; }}
  .ios-btn-blue {{
    background: var(--blue); color: #fff; border-color: transparent;
    box-shadow: 0 4px 14px rgba(0, 122, 255, 0.28), inset 0 1px 0 rgba(255,255,255,0.28);
  }}

  .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 18px; }}
  @media (max-width: 900px) {{ .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
  @media (max-width: 520px) {{ .kpi-grid {{ grid-template-columns: 1fr; }} }}
  .kpi-card {{ border-radius: 24px; padding: 20px 22px; animation: fadeSlide 0.45s var(--ease) both; }}
  .kpi-card:hover {{ transform: translateY(-3px); box-shadow: var(--shadow-hover); }}
  .kpi-top {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }}
  .kpi-icon {{ width: 36px; height: 36px; border-radius: 11px; display: grid; place-items: center; }}
  .kpi-tag {{ font-size: 0.74rem; color: var(--ink-3); font-weight: 560; }}
  .kpi-val {{ font-size: 2.2rem; font-weight: 700; letter-spacing: -0.035em; font-variant-numeric: tabular-nums; line-height: 1.05; }}
  .kpi-lbl {{ font-size: 0.84rem; color: var(--ink-2); font-weight: 540; margin-top: 5px; }}

  .viz-grid {{ display: grid; grid-template-columns: 1.15fr 0.95fr 1.1fr; gap: 16px; margin-bottom: 20px; }}
  @media (max-width: 1020px) {{ .viz-grid {{ grid-template-columns: 1fr; }} }}
  .card-sheet {{ border-radius: 26px; padding: 22px 24px; }}
  .sheet-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }}
  .sheet-title {{ font-size: 1rem; font-weight: 650; letter-spacing: -0.015em; }}
  .sheet-sub {{ font-size: 0.77rem; color: var(--ink-3); }}

  .cat-row {{ padding: 6px 8px; margin: 0 -8px 4px; border-radius: 12px; cursor: pointer; transition: background-color 0.18s; }}
  .cat-row:hover {{ background: var(--seg-bg); }}
  .cat-row-top {{ display: flex; justify-content: space-between; font-size: 0.84rem; margin-bottom: 6px; }}
  .cap-track {{ height: 7px; border-radius: 999px; background: var(--seg-bg); overflow: hidden; }}
  .cap-fill {{ height: 100%; border-radius: 999px; transition: width 0.8s var(--spring); }}

  .ring-layout {{ display: flex; align-items: center; justify-content: center; gap: 18px; flex-wrap: wrap; }}
  .ring-legend {{ display: flex; flex-direction: column; gap: 11px; min-width: 155px; }}
  .leg-item {{ display: flex; align-items: center; justify-content: space-between; font-size: 0.83rem; gap: 10px; }}
  .leg-left {{ display: flex; align-items: center; gap: 8px; color: var(--ink-2); }}
  .leg-dot {{ width: 9px; height: 9px; border-radius: 50%; }}

  .map-box {{
    position: relative; width: 100%; height: 215px; border-radius: 18px; overflow: hidden;
    background: radial-gradient(circle at center, rgba(0, 122, 255, 0.06), transparent 72%);
    border: 1px solid var(--hairline);
  }}
  .map-pin {{
    position: absolute; width: 11px; height: 11px; border-radius: 50%;
    border: 2px solid #fff; box-shadow: 0 2px 8px rgba(0,0,0,0.2);
    transform: translate(-50%, -50%); cursor: pointer; transition: transform 0.22s var(--spring);
  }}
  .map-pin:hover {{ transform: translate(-50%, -50%) scale(1.65); z-index: 10; }}
  .map-pin.is-new::after {{
    content: ""; position: absolute; inset: -5px; border-radius: 50%;
    border: 2px solid var(--green); animation: pulseSoft 2.2s ease-out infinite;
  }}
  .map-tip {{
    position: absolute; bottom: 8px; left: 8px; right: 8px; padding: 8px 12px;
    border-radius: 12px; font-size: 0.78rem; color: var(--ink-2);
  }}

  .toolbar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 12px; margin-bottom: 18px;
  }}
  .segmented {{
    position: relative; display: inline-flex; align-items: center;
    background: var(--seg-bg); padding: 3px; border-radius: 999px; user-select: none;
  }}
  .seg-thumb {{
    position: absolute; top: 3px; bottom: 3px; left: 3px; border-radius: 999px;
    background: var(--seg-thumb); box-shadow: var(--seg-shadow);
    transition: transform 0.36s var(--spring), width 0.36s var(--spring); pointer-events: none;
  }}
  .seg-btn {{
    position: relative; z-index: 1; border: none; background: transparent;
    color: var(--ink-2); font-family: inherit; font-size: 0.82rem; font-weight: 580;
    padding: 6px 14px; border-radius: 999px; cursor: pointer; white-space: nowrap;
  }}
  .seg-btn.active {{ color: var(--ink); font-weight: 620; }}

  .search-pill {{
    display: flex; align-items: center; gap: 8px; padding: 0 14px; height: 36px; border-radius: 999px;
    background: var(--glass); border: 1px solid var(--glass-border); min-width: 220px;
  }}
  .search-pill input {{
    border: none; background: transparent; outline: none; width: 100%;
    font-family: inherit; font-size: 0.84rem; color: var(--ink);
  }}
  select.ios-select {{
    appearance: none; font-family: inherit; font-size: 0.82rem; font-weight: 560;
    color: var(--ink); background: var(--glass); border: 1px solid var(--glass-border);
    border-radius: 999px; padding: 8px 28px 8px 13px; cursor: pointer; outline: none;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%2386868b' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");
    background-repeat: no-repeat; background-position: right 10px center;
  }}

  .leads-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 15px; }}
  .lead-card {{
    border-radius: 22px; padding: 18px 20px; display: flex; flex-direction: column; gap: 11px;
    animation: fadeSlide 0.36s var(--ease) both;
  }}
  .lead-card:hover {{ transform: translateY(-3px); box-shadow: var(--shadow-hover); }}
  .lead-head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }}
  .lead-title {{ font-size: 0.98rem; font-weight: 650; letter-spacing: -0.01em; line-height: 1.3; }}
  .lead-meta {{ font-size: 0.78rem; color: var(--ink-3); margin-top: 3px; }}
  .rating-pill {{
    flex-shrink: 0; font-size: 0.76rem; font-weight: 600; color: var(--ink-2);
    background: var(--seg-bg); padding: 4px 9px; border-radius: 999px; font-variant-numeric: tabular-nums;
  }}
  .tags-row {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .tag {{ font-size: 0.72rem; font-weight: 600; padding: 4px 10px; border-radius: 999px; }}
  .tag-green {{ background: var(--green-soft); color: var(--green); }}
  .tag-orange {{ background: var(--orange-soft); color: var(--orange); }}
  .tag-blue {{ background: var(--blue-soft); color: var(--blue); }}
  .tag-neutral {{ background: var(--seg-bg); color: var(--ink-2); }}

  .fresh-row {{ display: flex; align-items: center; gap: 10px; font-size: 0.76rem; color: var(--ink-3); }}
  .fresh-track {{ flex: 1; height: 5px; border-radius: 999px; background: var(--seg-bg); overflow: hidden; }}
  .fresh-fill {{ height: 100%; border-radius: 999px; }}

  .details-list {{
    display: flex; flex-direction: column; gap: 6px; font-size: 0.83rem; color: var(--ink-2);
    padding-top: 8px; border-top: 1px solid var(--hairline);
  }}
  .details-list a {{ color: var(--blue); text-decoration: none; word-break: break-all; }}
  .details-list a:hover {{ text-decoration: underline; }}

  .card-foot {{ display: flex; flex-wrap: wrap; gap: 7px; margin-top: auto; padding-top: 4px; }}
  .mini-pill {{
    font-family: inherit; font-size: 0.77rem; font-weight: 580; padding: 6px 11px; border-radius: 999px;
    border: 1px solid var(--hairline); background: var(--glass-subtle); color: var(--ink);
    cursor: pointer; text-decoration: none;
    transition: transform 0.18s var(--spring), background-color 0.18s ease;
  }}
  .mini-pill:hover {{ background: var(--glass-strong); }}
  .mini-pill:active {{ transform: scale(0.95); }}
  .mini-pill-green {{ background: var(--green-soft); color: var(--green); border-color: transparent; }}

  /* Showcase Sheet */
  .sheet-backdrop {{
    position: fixed; inset: 0; z-index: 80; background: rgba(15, 23, 42, 0.28);
    backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
    display: grid; place-items: center; padding: 20px; opacity: 0; pointer-events: none;
    transition: opacity 0.28s var(--ease);
  }}
  .sheet-backdrop.open {{ opacity: 1; pointer-events: auto; }}
  .sheet-dialog {{
    width: min(640px, 100%); border-radius: 30px; padding: 26px 28px;
    transform: translateY(22px) scale(0.96); transition: transform 0.4s var(--spring);
  }}
  .sheet-backdrop.open .sheet-dialog {{ transform: translateY(0) scale(1); }}
  .ios-group {{ border-radius: 18px; background: var(--glass-subtle); border: 1px solid var(--hairline); overflow: hidden; }}
  .ios-row {{ display: flex; justify-content: space-between; gap: 12px; padding: 12px 15px; border-bottom: 1px solid var(--hairline); font-size: 0.87rem; }}
  .ios-row:last-child {{ border-bottom: none; }}

  .toast {{
    position: fixed; top: 20px; left: 50%; z-index: 120;
    transform: translate(-50%, -28px) scale(0.94); opacity: 0; pointer-events: none;
    padding: 10px 18px; border-radius: 999px; font-size: 0.84rem; font-weight: 580;
    transition: transform 0.36s var(--spring), opacity 0.24s ease;
  }}
  .toast.show {{ transform: translate(-50%, 0) scale(1); opacity: 1; }}
  @media (max-width: 720px) {{ .navbar {{ border-radius: 24px; }} }}
</style>
</head>
<body>
<div class="wallpaper">
  <div class="orb orb-1"></div><div class="orb orb-2"></div>
  <div class="orb orb-3"></div><div class="orb orb-4"></div>
</div>

<div class="wrap">
  <div class="nav-wrap">
    <nav class="navbar glass-strong">
      <div class="brand">
        <div class="app-mark">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 21s-6-5.2-6-10a6 6 0 1 1 12 0c0 4.8-6 10-6 10Z"/><circle cx="12" cy="11" r="2.2"/>
          </svg>
        </div>
        <div>
          <div class="app-title">LeadPulse Report</div>
          <div class="app-sub">Businesses newer than {lookback_months} months &middot; {generated_at}</div>
        </div>
      </div>
      <div class="nav-actions">
        <button class="ios-btn ios-btn-blue" onclick="openShowcase()">Play Showcase</button>
        <button class="ios-btn" onclick="downloadFilteredCSV()">Export CSV</button>
        <button class="ios-btn ios-btn-icon" onclick="toggleTheme()" title="Switch Light / Dark Glass">
          <svg id="themeIcon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>
        </button>
      </div>
    </nav>
  </div>

  <section class="kpi-grid" id="kpiGrid"></section>

  <section class="viz-grid">
    <div class="card-sheet glass">
      <div class="sheet-head"><div class="sheet-title">Categories</div><span class="sheet-sub" id="catCount"></span></div>
      <div id="catBars"></div>
    </div>
    <div class="card-sheet glass">
      <div class="sheet-head"><div class="sheet-title">Outreach Mix</div><span class="sheet-sub">Contact split</span></div>
      <div class="ring-layout" id="ringLayout"></div>
    </div>
    <div class="card-sheet glass">
      <div class="sheet-head"><div class="sheet-title">Locations</div><span class="sheet-sub">Green pulse = new</span></div>
      <div class="map-box" id="mapBox">
        <div class="map-tip glass-strong" id="mapTip">Hover a pin to inspect business details</div>
      </div>
    </div>
  </section>

  <section class="toolbar">
    <div class="segmented" id="filterSeg">
      <div class="seg-thumb"></div>
      <button class="seg-btn active" data-filter="all">All</button>
      <button class="seg-btn" data-filter="new6m">New &le;{lookback_months}m</button>
      <button class="seg-btn" data-filter="email">Has Email</button>
      <button class="seg-btn" data-filter="hot">No Website</button>
    </div>
    <div style="display:flex; gap:8px; flex-wrap:wrap; align-items:center;">
      <select class="ios-select" id="catSelect"><option value="">All Categories</option></select>
      <div class="search-pill">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
        <input id="searchInput" type="search" placeholder="Search businesses…" />
      </div>
    </div>
  </section>

  <section class="leads-grid" id="cardsGrid"></section>
</div>

<div class="sheet-backdrop" id="showcaseBackdrop" onclick="if(event.target===this) closeShowcase()">
  <div class="sheet-dialog glass-strong">
    <div class="cap-track" style="height:4px; margin-bottom:20px;"><div id="scBar" class="cap-fill" style="width:0%; background:var(--blue); transition:width 0.12s linear;"></div></div>
    <div id="scBody"></div>
    <div style="display:flex; justify-content:space-between; align-items:center; margin-top:22px;">
      <div style="display:flex; gap:8px;">
        <button class="ios-btn" onclick="stepSc(-1)">Previous</button>
        <button class="ios-btn" id="scPauseBtn" onclick="toggleScPause()">Pause</button>
        <button class="ios-btn" onclick="stepSc(1)">Next</button>
      </div>
      <button class="ios-btn" onclick="closeShowcase()">Done</button>
    </div>
  </div>
</div>

<div class="toast glass-strong" id="toast"></div>

<script>
const LEADS = {data_json};
let activeFilter = "all";
let activeCat = "";
let searchTerm = "";

function esc(s) {{
  return String(s ?? "").replace(/[&<>"']/g, m => ({{ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;" }}[m]));
}}
function toast(msg) {{
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(window.__t);
  window.__t = setTimeout(() => t.classList.remove("show"), 2200);
}}
function copyText(v, lbl) {{
  navigator.clipboard?.writeText(v).then(() => toast("Copied " + lbl));
}}
function toggleTheme() {{
  const r = document.documentElement;
  const next = r.getAttribute("data-theme") === "dark" ? "light" : "dark";
  r.setAttribute("data-theme", next);
  document.getElementById("themeIcon").innerHTML = next === "dark"
    ? '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>'
    : '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>';
}}
function positionThumb() {{
  const wrap = document.getElementById("filterSeg");
  const act = wrap.querySelector(".seg-btn.active");
  const th = wrap.querySelector(".seg-thumb");
  if (!act || !th) return;
  th.style.width = act.offsetWidth + "px";
  th.style.transform = `translateX(${{act.offsetLeft - 3}}px)`;
}}
function countUp(el, target) {{
  const t0 = performance.now();
  function f(now) {{
    const p = Math.min((now - t0) / 700, 1);
    el.textContent = Math.round(target * (1 - Math.pow(1 - p, 3))).toLocaleString();
    if (p < 1) requestAnimationFrame(f);
  }}
  requestAnimationFrame(f);
}}

function renderKPIs() {{
  const total = LEADS.length;
  const new6 = LEADS.filter(l => l.is_new).length;
  const emails = LEADS.filter(l => l.emails.length > 0).length;
  const hot = LEADS.filter(l => l.segment.includes("No Website (Hot)")).length;
  const items = [
    {{ lbl: "Total Businesses", val: total, tag: "Unique", bg: "var(--blue-soft)", col: "var(--blue)", svg: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/>' }},
    {{ lbl: "New (Last {lookback_months}m)", val: new6, tag: total ? Math.round((new6/total)*100) + "%" : "0%", bg: "var(--green-soft)", col: "var(--green)", svg: '<circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15 14"/>' }},
    {{ lbl: "With Email", val: emails, tag: "Cold email", bg: "var(--indigo-soft)", col: "var(--indigo)", svg: '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="m3 7 9 6 9-6"/>' }},
    {{ lbl: "No Website", val: hot, tag: "Phone / WhatsApp", bg: "var(--orange-soft)", col: "var(--orange)", svg: '<path d="M22 16.9v3a2 2 0 0 1-2.2 2A19.8 19.8 0 0 1 11.2 19a19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 2 .7 2.8a2 2 0 0 1-.5 2.1L8.1 9.9a16 16 0 0 0 6 6l1.3-1.2a2 2 0 0 1 2.1-.5c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2Z"/>' }},
  ];
  const g = document.getElementById("kpiGrid");
  g.innerHTML = items.map((it, i) => `
    <div class="kpi-card glass" style="animation-delay:${{i * 60}}ms">
      <div class="kpi-top">
        <div class="kpi-icon" style="background:${{it.bg}}; color:${{it.col}}">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${{it.svg}}</svg>
        </div>
        <span class="kpi-tag">${{it.tag}}</span>
      </div>
      <div class="kpi-val" data-t="${{it.val}}">0</div>
      <div class="kpi-lbl">${{it.lbl}}</div>
    </div>
  `).join("");
  g.querySelectorAll(".kpi-val").forEach(el => countUp(el, Number(el.dataset.t)));
}}

function renderCharts() {{
  const cols = ["var(--blue)", "var(--green)", "var(--indigo)", "var(--orange)", "#32ade6"];
  const map = {{}};
  LEADS.forEach(l => {{
    map[l.group] = map[l.group] || {{ t: 0, n: 0 }};
    map[l.group].t++;
    if (l.is_new) map[l.group].n++;
  }});
  const cats = Object.entries(map).sort((a, b) => b[1].t - a[1].t);
  document.getElementById("catCount").textContent = cats.length + " groups";
  const maxC = Math.max(...cats.map(c => c[1].t), 1);
  document.getElementById("catBars").innerHTML = cats.slice(0, 6).map(([name, st], i) => `
    <div class="cat-row" onclick="selectCat('${{esc(name)}}')">
      <div class="cat-row-top">
        <span style="font-weight:560">${{esc(name)}}</span>
        <span style="color:var(--ink-3)"><strong style="color:var(--ink)">${{st.t}}</strong> &middot; ${{st.n}} new</span>
      </div>
      <div class="cap-track"><div class="cap-fill" style="width:${{Math.max(8, Math.round((st.t/maxC)*100))}}%; background:${{cols[i % cols.length]}}"></div></div>
    </div>
  `).join("");

  const sel = document.getElementById("catSelect");
  cats.forEach(([n, st]) => {{
    const o = document.createElement("option");
    o.value = n; o.textContent = `${{n}} (${{st.t}})`;
    sel.appendChild(o);
  }});

  const emailCnt = LEADS.filter(l => l.emails.length > 0).length;
  const hotCnt = LEADS.filter(l => l.emails.length === 0 && l.phone && !l.website).length;
  const pwCnt = LEADS.filter(l => l.emails.length === 0 && l.phone && l.website).length;
  const segs = [
    {{ label: "Has Email", val: emailCnt, color: "var(--blue)" }},
    {{ label: "No Website", val: hotCnt, color: "var(--orange)" }},
    {{ label: "Phone & Web", val: pwCnt, color: "var(--green)" }},
  ].filter(s => s.val > 0);
  const tot = Math.max(LEADS.length, 1), r = 52, circ = 2 * Math.PI * r;
  let off = 0;
  const arcs = segs.map(s => {{
    const len = Math.max(2, (s.val / tot) * circ - 4);
    const out = `<circle cx="68" cy="68" r="${{r}}" fill="none" stroke="${{s.color}}" stroke-width="13" stroke-dasharray="${{len}} ${{circ - len}}" stroke-dashoffset="${{-off}}" stroke-linecap="round" />`;
    off += (s.val / tot) * circ;
    return out;
  }}).join("");

  document.getElementById("ringLayout").innerHTML = `
    <div style="position:relative; width:136px; height:136px; display:grid; place-items:center;">
      <svg width="136" height="136" viewBox="0 0 136 136" style="transform:rotate(-90deg)">
        <circle cx="68" cy="68" r="${{r}}" fill="none" stroke="var(--seg-bg)" stroke-width="13" />
        ${{arcs}}
      </svg>
      <div style="position:absolute; text-align:center;">
        <div style="font-size:1.3rem; font-weight:700;">${{LEADS.length}}</div>
        <div style="font-size:0.7rem; color:var(--ink-3);">Total</div>
      </div>
    </div>
    <div class="ring-legend">
      ${{segs.map(s => `<div class="leg-item"><span class="leg-left"><span class="leg-dot" style="background:${{s.color}}"></span>${{s.label}}</span><strong>${{s.val}}</strong></div>`).join("")}}
    </div>
  `;

  const box = document.getElementById("mapBox"), tip = document.getElementById("mapTip");
  const geo = LEADS.filter(l => typeof l.lat === "number" && typeof l.lng === "number");
  if (geo.length) {{
    const lats = geo.map(l => l.lat), lngs = geo.map(l => l.lng);
    const minLat = Math.min(...lats), maxLat = Math.max(...lats), minLng = Math.min(...lngs), maxLng = Math.max(...lngs);
    const sLat = Math.max(maxLat - minLat, 0.01), sLng = Math.max(maxLng - minLng, 0.01);
    geo.forEach(l => {{
      const p = document.createElement("div");
      p.className = "map-pin" + (l.is_new ? " is-new" : "");
      p.style.left = (10 + ((l.lng - minLng) / sLng) * 80) + "%";
      p.style.top = (76 - ((l.lat - minLat) / sLat) * 60) + "%";
      p.style.background = l.is_new ? "var(--green)" : (l.emails.length ? "var(--blue)" : "var(--orange)");
      p.onmouseenter = p.onclick = () => {{
        tip.innerHTML = `<strong style="color:var(--ink)">${{esc(l.name)}}</strong> &middot; ${{esc(l.freshness_status)}} &middot; ${{esc(l.phone || "No phone")}}`;
      }};
      box.appendChild(p);
    }});
  }}
}}

function selectCat(name) {{
  activeCat = activeCat === name ? "" : name;
  document.getElementById("catSelect").value = activeCat;
  renderCards();
}}

function getFiltered() {{
  return LEADS.filter(l => {{
    if (activeFilter === "new6m" && !l.is_new) return false;
    if (activeFilter === "email" && l.emails.length === 0) return false;
    if (activeFilter === "hot" && !(l.website_type !== "Website" || l.website_audit_status === "Broken / Unreachable" || l.website_audit_status === "Needs Upgrade")) return false;
    if (activeCat && l.group !== activeCat) return false;
    if (searchTerm) {{
      const hay = (l.name + " " + l.category + " " + l.group + " " + l.phone + " " + l.emails.join(" ") + " " + l.address).toLowerCase();
      if (!hay.includes(searchTerm)) return false;
    }}
    return true;
  }});
}}

function renderCards() {{
  const list = getFiltered();
  const grid = document.getElementById("cardsGrid");
  if (!list.length) {{
    grid.innerHTML = '<div class="card-sheet glass" style="grid-column:1/-1; text-align:center; color:var(--ink-3);">No businesses match these filters.</div>';
    return;
  }}
  grid.innerHTML = list.map((l, idx) => {{
    const isHot = l.segment.includes("No Website (Hot)");
    const wa = l.phone_norm || (l.phone || "").replace(/\\D/g, "");
    const barCol = l.freshness_score >= 75 ? "var(--green)" : (l.freshness_score >= 45 ? "var(--orange)" : "var(--ink-3)");
    return `
      <article class="lead-card glass" style="animation-delay:${{Math.min(idx * 25, 260)}}ms">
        <div class="lead-head">
          <div>
            <div class="lead-title">${{esc(l.name)}}</div>
            <div class="lead-meta">${{esc(l.group)}} &middot; ${{esc(l.category)}}</div>
          </div>
          <span class="rating-pill">${{l.rating || "—"}} (${{l.reviews}})</span>
        </div>
        <div class="tags-row">
          <span class="tag ${{l.is_new ? 'tag-green' : 'tag-neutral'}}">${{esc(l.freshness_status)}}</span>
          <span class="tag tag-blue">Opp ${{l.opportunity_score || 50}}%</span>
          ${{l.website_type === 'None' ? '<span class="tag tag-orange">No Website</span>' : ''}}
          ${{l.website_type === 'Social / Directory' ? `<span class="tag tag-orange">${{esc(l.website_tech || 'Social Only')}}</span>` : ''}}
          ${{l.website_audit_status === 'Broken / Unreachable' ? '<span class="tag tag-orange">Broken Site</span>' : ''}}
          ${{l.website_audit_status === 'Needs Upgrade' ? '<span class="tag tag-orange">Needs Upgrade</span>' : ''}}
          ${{l.emails.length ? '<span class="tag tag-blue">Email</span>' : ''}}
        </div>
        <div class="fresh-row">
          <span>Freshness ${{l.freshness_score}}%</span>
          <div class="fresh-track"><div class="fresh-fill" style="width:${{l.freshness_score}}%; background:${{barCol}}"></div></div>
        </div>
        <div class="details-list">
          ${{l.pitch_angle ? `<div style="font-size:0.8rem; color:var(--ink); font-weight:520">${{esc(l.pitch_angle)}}</div>` : ""}}
          <div style="font-size:0.77rem; color:var(--ink-3)">${{esc(l.freshness_reason)}}</div>
          ${{l.emails.length ? `<div><strong>${{esc(l.emails.join(", "))}}</strong></div>` : ""}}
          ${{l.phone ? `<div>${{esc(l.phone)}}</div>` : ""}}
          ${{l.website ? `<div><a href="${{esc(l.website)}}" target="_blank" rel="noopener">${{esc(l.website.replace(/^https?:\\/\\/(www\\.)?/, "").replace(/\\/$/, ""))}}</a>${{l.website_tech ? ` <span style="color:var(--ink-3); font-size:0.74rem">(${{esc(l.website_tech)}})</span>` : ""}}</div>` : '<div style="color:var(--orange); font-weight:520">No website listed</div>'}}
        </div>
        <div class="card-foot">
          ${{l.emails.length ? `<button class="mini-pill" onclick="copyText('${{esc(l.emails[0])}}', 'email')">Copy Email</button>` : ""}}
          ${{l.phone ? `<button class="mini-pill" onclick="copyText('${{esc(l.phone)}}', 'phone')">Copy Phone</button>` : ""}}
          ${{wa ? `<a class="mini-pill mini-pill-green" href="https://wa.me/${{wa}}?text=${{encodeURIComponent('Hi ' + l.business_name + ' team, we are reaching out from Jiryan (Software & Web Development) — we came across your listing on Google Maps and would love to share a quick idea for your website & online bookings.\\n\\nOur software company profile: https://jiryan.vercel.app/')}}" target="_blank" rel="noopener">WhatsApp</a>` : ""}}
          ${{l.maps_link ? `<a class="mini-pill" href="${{esc(l.maps_link)}}" target="_blank" rel="noopener">Maps</a>` : ""}}
        </div>
      </article>
    `;
  }}).join("");
}}

function downloadFilteredCSV() {{
  const list = getFiltered();
  const headers = ["Business Name","Category","Group","Freshness","Score","Emails","Phone","Website","Rating","Reviews","Address","Maps Link"];
  const rows = list.map(l => [
    l.name, l.category, l.group, l.freshness_status, l.freshness_score,
    l.emails.join("; "), l.phone, l.website, l.rating, l.reviews, l.address, l.maps_link
  ].map(v => '"' + String(v ?? "").replace(/"/g, '""') + '"').join(","));
  const blob = new Blob(["\\ufeff" + headers.join(",") + "\\n" + rows.join("\\n")], {{ type: "text/csv;charset=utf-8;" }});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = "leads_filtered.csv"; a.click();
}}

let scList = [], scIdx = 0, scPaused = false, scTimer = null;
function openShowcase() {{
  scList = getFiltered();
  if (!scList.length) {{ toast("No leads to showcase"); return; }}
  scIdx = 0; scPaused = false;
  document.getElementById("scPauseBtn").textContent = "Pause";
  document.getElementById("showcaseBackdrop").classList.add("open");
  renderSc();
}}
function closeShowcase() {{ clearInterval(scTimer); document.getElementById("showcaseBackdrop").classList.remove("open"); }}
function toggleScPause() {{ scPaused = !scPaused; document.getElementById("scPauseBtn").textContent = scPaused ? "Resume" : "Pause"; }}
function stepSc(d) {{ scIdx = (scIdx + d + scList.length) % scList.length; renderSc(); }}
function renderSc() {{
  clearInterval(scTimer);
  const l = scList[scIdx], bar = document.getElementById("scBar");
  bar.style.width = "0%";
  document.getElementById("scBody").innerHTML = `
    <div style="animation:fadeSlide 0.35s var(--ease)">
      <div style="display:flex; justify-content:space-between; margin-bottom:10px;">
        <span class="tag ${{l.is_new ? 'tag-green' : 'tag-neutral'}}">${{esc(l.freshness_status)}} &middot; ${{l.freshness_score}}%</span>
        <span style="font-size:0.8rem; color:var(--ink-3)">${{scIdx + 1}} of ${{scList.length}}</span>
      </div>
      <h2 style="font-size:1.5rem; font-weight:700; letter-spacing:-0.025em; margin-bottom:4px;">${{esc(l.name)}}</h2>
      <div style="font-size:0.86rem; color:var(--ink-3); margin-bottom:16px;">${{esc(l.group)}} &middot; ${{esc(l.category)}} &middot; ${{l.rating || "—"}} (${{l.reviews}} reviews)</div>
      <div class="ios-group">
        <div class="ios-row"><span style="color:var(--ink-3)">Freshness</span><span style="font-weight:560; text-align:right">${{esc(l.freshness_reason)}}</span></div>
        <div class="ios-row"><span style="color:var(--ink-3)">Email</span><span style="font-weight:560">${{esc(l.emails.join(", ") || "Not listed")}}</span></div>
        <div class="ios-row"><span style="color:var(--ink-3)">Phone</span><span style="font-weight:560">${{esc(l.phone || "Not listed")}}</span></div>
        <div class="ios-row"><span style="color:var(--ink-3)">Website</span><span style="font-weight:560; color:${{l.website ? 'var(--blue)' : 'var(--orange)'}}">${{esc(l.website || "No website")}}</span></div>
      </div>
    </div>
  `;
  let pct = 0;
  scTimer = setInterval(() => {{
    if (scPaused) return;
    pct += 2.5; bar.style.width = pct + "%";
    if (pct >= 100) stepSc(1);
  }}, 115);
}}

document.querySelectorAll("#filterSeg .seg-btn").forEach(btn => {{
  btn.onclick = () => {{
    document.querySelectorAll("#filterSeg .seg-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    positionThumb();
    activeFilter = btn.dataset.filter;
    renderCards();
  }};
}});
document.getElementById("catSelect").onchange = e => {{ activeCat = e.target.value; renderCards(); }};
document.getElementById("searchInput").oninput = e => {{ searchTerm = e.target.value.trim().toLowerCase(); renderCards(); }};
window.addEventListener("resize", positionThumb);

renderKPIs();
renderCharts();
renderCards();
requestAnimationFrame(positionThumb);
</script>
</body>
</html>
"""
    output_path.write_text(html, encoding="utf-8")
    return output_path
