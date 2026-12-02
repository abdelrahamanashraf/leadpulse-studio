#!/usr/bin/env python3
"""Generate a standalone, animated visual HTML report from deduplicated leads.

Outputs:
  - output/leads_visual_report.html

Features:
  - Zero external CDN dependencies (works offline anywhere)
  - Smooth entrance animations, animated KPI counters, staggered lead cards
  - Animated SVG charts: Category Bar Chart, Outreach Donut Chart, Freshness Timeline
  - Interactive geo scatter map of scraped business locations with pulsing pins
  - Live filters: New Last 6 Months, Confirmed New, Has Email, Phone Only / No Website, Category, Search
  - Built-in Cinematic Showcase / Presentation Auto-Play Mode for sharing with clients/teams
  - One-click WhatsApp, Copy Email, Copy Phone, and CSV download right from the report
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
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    # Compact payload for fast rendering in the standalone HTML file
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
                "earliest_review": r.get("earliest_review_date", ""),
                "latest_review": r.get("latest_review_date", ""),
                "lat": r.get("latitude"),
                "lng": r.get("longitude"),
                "first_seen": r.get("first_seen", ""),
            }
        )

    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>LeadPulse — Visual & Animated Business Report (Last {lookback_months} Months)</title>
<style>
  :root {{
    --bg: #070b14;
    --bg2: #0d1424;
    --card: rgba(17, 25, 45, 0.78);
    --card-border: rgba(148, 163, 184, 0.14);
    --text: #f1f5f9;
    --muted: #94a3b8;
    --emerald: #10b981;
    --cyan: #06b6d4;
    --amber: #f59e0b;
    --violet: #8b5cf6;
    --rose: #f43f5e;
    --glow-emerald: rgba(16, 185, 129, 0.25);
    --glow-cyan: rgba(6, 182, 212, 0.25);
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    background: radial-gradient(circle at 12% 8%, rgba(6, 182, 212, 0.14), transparent 36%),
                radial-gradient(circle at 88% 12%, rgba(139, 92, 246, 0.14), transparent 38%),
                radial-gradient(circle at 50% 90%, rgba(16, 185, 129, 0.10), transparent 40%),
                var(--bg);
    color: var(--text);
    min-height: 100vh;
    line-height: 1.5;
    overflow-x: hidden;
  }}

  /* Animated ambient particles background */
  .bg-grid {{
    position: fixed; inset: 0; pointer-events: none; z-index: 0;
    background-image: linear-gradient(rgba(148,163,184,0.035) 1px, transparent 1px),
                      linear-gradient(90deg, rgba(148,163,184,0.035) 1px, transparent 1px);
    background-size: 44px 44px;
    mask-image: radial-gradient(circle at center, black 35%, transparent 90%);
  }}

  .wrap {{
    position: relative; z-index: 1;
    max-width: 1380px; margin: 0 auto; padding: 28px 22px 72px;
  }}

  @keyframes fadeUp {{
    from {{ opacity: 0; transform: translateY(18px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}
  @keyframes pulseRing {{
    0% {{ transform: scale(0.8); opacity: 0.9; }}
    70% {{ transform: scale(2.2); opacity: 0; }}
    100% {{ transform: scale(2.2); opacity: 0; }}
  }}
  @keyframes shimmer {{
    0% {{ background-position: -200% 0; }}
    100% {{ background-position: 200% 0; }}
  }}
  @keyframes growBar {{
    from {{ transform: scaleX(0); }}
    to {{ transform: scaleX(1); }}
  }}
  @keyframes floatSlow {{
    0%, 100% {{ transform: translateY(0px); }}
    50% {{ transform: translateY(-4px); }}
  }}

  /* Header */
  header {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 16px; margin-bottom: 26px; animation: fadeUp 0.6s ease both;
  }}
  .brand {{ display: flex; align-items: center; gap: 14px; }}
  .logo {{
    width: 48px; height: 48px; border-radius: 14px;
    background: linear-gradient(135deg, var(--emerald), var(--cyan));
    display: grid; place-items: center; font-weight: 800; font-size: 20px; color: #041016;
    box-shadow: 0 0 28px var(--glow-cyan); animation: floatSlow 4s ease-in-out infinite;
  }}
  h1 {{
    font-size: 1.65rem; font-weight: 800; letter-spacing: -0.02em;
    background: linear-gradient(90deg, #fff, #99f6e4, #38bdf8);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
  }}
  .subtitle {{ color: var(--muted); font-size: 0.9rem; margin-top: 2px; }}

  .header-actions {{ display: flex; gap: 10px; flex-wrap: wrap; }}
  .btn {{
    appearance: none; border: 1px solid var(--card-border);
    background: rgba(30, 41, 59, 0.72); color: var(--text);
    padding: 10px 16px; border-radius: 12px; font-size: 0.88rem; font-weight: 600;
    cursor: pointer; transition: all 0.2s ease; display: inline-flex; align-items: center; gap: 8px;
    backdrop-filter: blur(10px);
  }}
  .btn:hover {{ transform: translateY(-1px); border-color: rgba(56, 189, 248, 0.45); background: rgba(30, 41, 59, 0.95); }}
  .btn-primary {{
    background: linear-gradient(135deg, var(--emerald), var(--cyan));
    color: #041118; border: none; box-shadow: 0 6px 24px rgba(6, 182, 212, 0.3);
  }}
  .btn-primary:hover {{ filter: brightness(1.08); transform: translateY(-2px); }}

  /* KPI Grid */
  .kpi-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 16px; margin-bottom: 24px;
  }}
  .kpi {{
    background: var(--card); border: 1px solid var(--card-border); border-radius: 18px;
    padding: 20px; position: relative; overflow: hidden; backdrop-filter: blur(14px);
    animation: fadeUp 0.6s ease both; transition: transform 0.25s ease, border-color 0.25s ease;
  }}
  .kpi:hover {{ transform: translateY(-4px); border-color: rgba(56, 189, 248, 0.35); }}
  .kpi::after {{
    content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
    background: var(--accent, var(--cyan));
  }}
  .kpi-label {{ color: var(--muted); font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.08em; font-weight: 600; }}
  .kpi-val {{ font-size: 2.15rem; font-weight: 800; margin: 6px 0 2px; letter-spacing: -0.03em; }}
  .kpi-sub {{ font-size: 0.82rem; color: var(--muted); }}

  /* Charts Row */
  .charts-grid {{
    display: grid; grid-template-columns: 1.25fr 1fr 1.05fr; gap: 18px; margin-bottom: 24px;
  }}
  @media (max-width: 1080px) {{ .charts-grid {{ grid-template-columns: 1fr; }} }}
  .panel {{
    background: var(--card); border: 1px solid var(--card-border); border-radius: 18px;
    padding: 20px; backdrop-filter: blur(14px); animation: fadeUp 0.7s ease both;
  }}
  .panel-title {{
    font-size: 0.96rem; font-weight: 700; margin-bottom: 14px;
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
  }}
  .panel-badge {{
    font-size: 0.72rem; padding: 3px 9px; border-radius: 999px;
    background: rgba(6, 182, 212, 0.14); color: #67e8f9; font-weight: 600;
  }}

  /* Animated Bars */
  .bar-row {{ margin-bottom: 11px; }}
  .bar-meta {{ display: flex; justify-content: space-between; font-size: 0.83rem; margin-bottom: 5px; }}
  .bar-track {{
    height: 10px; border-radius: 999px; background: rgba(148, 163, 184, 0.12); overflow: hidden;
  }}
  .bar-fill {{
    height: 100%; border-radius: 999px; transform-origin: left center;
    animation: growBar 0.9s cubic-bezier(0.22, 1, 0.36, 1) both;
  }}

  /* Donut Chart */
  .donut-wrap {{ display: flex; align-items: center; gap: 18px; flex-wrap: wrap; justify-content: center; }}
  .donut-legend {{ display: flex; flex-direction: column; gap: 10px; flex: 1; min-width: 150px; }}
  .legend-item {{ display: flex; align-items: center; justify-content: space-between; font-size: 0.84rem; gap: 8px; }}
  .legend-dot {{ width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }}
  .legend-left {{ display: flex; align-items: center; gap: 8px; color: #cbd5e1; }}

  /* Geo Map Canvas */
  .geo-box {{
    position: relative; width: 100%; height: 220px; border-radius: 14px;
    background: radial-gradient(circle at center, rgba(16, 185, 129, 0.08), rgba(7, 11, 20, 0.85));
    border: 1px solid rgba(148, 163, 184, 0.12); overflow: hidden;
  }}
  .geo-pin {{
    position: absolute; width: 10px; height: 10px; border-radius: 50%;
    transform: translate(-50%, -50%); cursor: pointer; transition: transform 0.2s;
  }}
  .geo-pin:hover {{ transform: translate(-50%, -50%) scale(1.7); z-index: 10; }}
  .geo-pin.new::after {{
    content: ""; position: absolute; inset: -4px; border-radius: 50%;
    border: 2px solid var(--emerald); animation: pulseRing 2.2s infinite;
  }}
  .geo-tooltip {{
    position: absolute; bottom: 10px; left: 10px; right: 10px;
    background: rgba(7, 11, 20, 0.9); border: 1px solid var(--card-border);
    padding: 8px 12px; border-radius: 10px; font-size: 0.8rem; color: #e2e8f0;
    pointer-events: none;
  }}

  /* Filter Toolbar */
  .toolbar {{
    display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between;
    background: var(--card); border: 1px solid var(--card-border); border-radius: 16px;
    padding: 14px 16px; margin-bottom: 20px; backdrop-filter: blur(14px);
  }}
  .pill-group {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .pill {{
    border: 1px solid var(--card-border); background: rgba(15, 23, 42, 0.7);
    color: var(--muted); padding: 7px 13px; border-radius: 999px; font-size: 0.82rem;
    font-weight: 600; cursor: pointer; transition: all 0.2s;
  }}
  .pill:hover {{ color: var(--text); border-color: rgba(56, 189, 248, 0.4); }}
  .pill.active {{
    background: linear-gradient(135deg, rgba(16,185,129,0.22), rgba(6,182,212,0.22));
    color: #fff; border-color: var(--emerald); box-shadow: 0 0 16px rgba(16, 185, 129, 0.2);
  }}
  .controls-right {{ display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }}
  input.search, select.filter-select {{
    background: rgba(7, 11, 20, 0.8); border: 1px solid var(--card-border); color: var(--text);
    padding: 8px 12px; border-radius: 10px; font-size: 0.85rem; outline: none;
  }}
  input.search:focus, select.filter-select:focus {{ border-color: var(--cyan); }}

  /* Cards Grid */
  .cards-grid {{
    display: grid; grid-template-columns: repeat(auto-fill, minmax(335px, 1fr));
    gap: 16px;
  }}
  .lead-card {{
    background: var(--card); border: 1px solid var(--card-border); border-radius: 18px;
    padding: 18px; display: flex; flex-direction: column; gap: 11px;
    backdrop-filter: blur(14px); transition: transform 0.24s ease, border-color 0.24s ease, box-shadow 0.24s ease;
    animation: fadeUp 0.45s ease both;
  }}
  .lead-card:hover {{
    transform: translateY(-4px); border-color: rgba(6, 182, 212, 0.45);
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.35);
  }}
  .lead-card.is-new {{ border-left: 3px solid var(--emerald); }}
  .lead-card.is-hot {{ border-left: 3px solid var(--amber); }}
  .lead-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }}
  .lead-name {{ font-weight: 700; font-size: 1.03rem; color: #fff; line-height: 1.3; }}
  .lead-cat {{ font-size: 0.78rem; color: var(--muted); margin-top: 2px; }}
  .badges {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .badge {{
    font-size: 0.72rem; font-weight: 700; padding: 3px 9px; border-radius: 999px;
    display: inline-flex; align-items: center; gap: 4px;
  }}
  .b-new {{ background: rgba(16, 185, 129, 0.16); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.35); }}
  .b-hot {{ background: rgba(245, 158, 11, 0.16); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.35); }}
  .b-email {{ background: rgba(6, 182, 212, 0.16); color: #38bdf8; border: 1px solid rgba(6, 182, 212, 0.35); }}
  .b-est {{ background: rgba(148, 163, 184, 0.12); color: #94a3b8; border: 1px solid rgba(148, 163, 184, 0.2); }}

  .freshness-bar-wrap {{ display: flex; align-items: center; gap: 10px; font-size: 0.77rem; color: var(--muted); }}
  .freshness-track {{ flex: 1; height: 6px; border-radius: 999px; background: rgba(148,163,184,0.14); overflow: hidden; }}
  .freshness-fill {{ height: 100%; border-radius: 999px; }}

  .lead-info {{ font-size: 0.84rem; color: #cbd5e1; display: flex; flex-direction: column; gap: 5px; }}
  .lead-info a {{ color: #38bdf8; text-decoration: none; word-break: break-all; }}
  .lead-info a:hover {{ text-decoration: underline; }}

  .lead-actions {{ display: flex; flex-wrap: wrap; gap: 7px; margin-top: auto; padding-top: 6px; }}
  .act-btn {{
    font-size: 0.77rem; font-weight: 600; padding: 6px 10px; border-radius: 9px;
    border: 1px solid var(--card-border); background: rgba(15, 23, 42, 0.8);
    color: #e2e8f0; cursor: pointer; text-decoration: none; transition: all 0.18s;
  }}
  .act-btn:hover {{ border-color: var(--cyan); color: #fff; background: rgba(30, 41, 59, 0.95); }}
  .act-wa {{ border-color: rgba(16, 185, 129, 0.4); color: #34d399; }}

  /* Showcase Modal (Animated Presentation Mode) */
  .showcase-overlay {{
    position: fixed; inset: 0; z-index: 100; display: none; place-items: center;
    background: rgba(4, 7, 14, 0.92); backdrop-filter: blur(18px); padding: 24px;
  }}
  .showcase-overlay.open {{ display: grid; animation: fadeUp 0.3s ease; }}
  .showcase-stage {{
    width: min(760px, 100%); background: linear-gradient(155deg, #0f172a, #090e1c);
    border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 26px; padding: 34px;
    box-shadow: 0 24px 80px rgba(6, 182, 212, 0.22); position: relative;
  }}
  .showcase-progress {{
    height: 4px; background: rgba(148,163,184,0.18); border-radius: 99px; overflow: hidden; margin-bottom: 22px;
  }}
  .showcase-progress-bar {{
    height: 100%; width: 0%; background: linear-gradient(90deg, var(--emerald), var(--cyan));
    transition: width 0.25s linear;
  }}
  .toast {{
    position: fixed; bottom: 22px; right: 22px; z-index: 200;
    background: #0f172a; border: 1px solid var(--emerald); color: #fff;
    padding: 10px 16px; border-radius: 12px; font-size: 0.85rem; font-weight: 600;
    box-shadow: 0 10px 30px rgba(0,0,0,0.45); opacity: 0; pointer-events: none;
    transform: translateY(10px); transition: all 0.25s;
  }}
  .toast.show {{ opacity: 1; transform: translateY(0); }}
</style>
</head>
<body>
<div class="bg-grid"></div>
<div class="wrap">
  <header>
    <div class="brand">
      <div class="logo">LP</div>
      <div>
        <h1>LeadPulse Visual Report</h1>
        <div class="subtitle">New Businesses (Last {lookback_months} Months) Across All Categories &bull; Generated {generated_at}</div>
      </div>
    </div>
    <div class="header-actions">
      <button class="btn btn-primary" onclick="openShowcase()">&#9654; Play Animated Showcase</button>
      <button class="btn" onclick="downloadFilteredCSV()">&#11015; Export Filtered CSV</button>
    </div>
  </header>

  <section class="kpi-grid" id="kpiGrid"></section>

  <section class="charts-grid">
    <div class="panel">
      <div class="panel-title">Categories Breakdown <span class="panel-badge" id="catCountBadge">0 categories</span></div>
      <div id="catBars"></div>
    </div>
    <div class="panel">
      <div class="panel-title">Outreach Segments <span class="panel-badge">Animated</span></div>
      <div class="donut-wrap" id="donutWrap"></div>
    </div>
    <div class="panel">
      <div class="panel-title">Geo Radar Map <span class="panel-badge">Pulsing = New &le; {lookback_months}m</span></div>
      <div class="geo-box" id="geoBox">
        <div class="geo-tooltip" id="geoTip">Hover any glowing pin to inspect business details</div>
      </div>
    </div>
  </section>

  <section class="toolbar">
    <div class="pill-group" id="filterPills">
      <button class="pill active" data-filter="all">All Leads</button>
      <button class="pill" data-filter="new6m">&#10024; New Last {lookback_months} Months</button>
      <button class="pill" data-filter="email">&#9993; Has Email</button>
      <button class="pill" data-filter="hot">&#128293; Phone Only / No Website</button>
    </div>
    <div class="controls-right">
      <select class="filter-select" id="catSelect"><option value="">All Categories</option></select>
      <input class="search" id="searchInput" type="search" placeholder="Search name, phone, email, address..." />
    </div>
  </section>

  <section class="cards-grid" id="cardsGrid"></section>
</div>

<div class="showcase-overlay" id="showcaseOverlay">
  <div class="showcase-stage">
    <div class="showcase-progress"><div class="showcase-progress-bar" id="showcaseBar"></div></div>
    <div id="showcaseContent"></div>
    <div style="display:flex; justify-content:space-between; align-items:center; margin-top:24px; gap:10px;">
      <div style="display:flex; gap:8px;">
        <button class="btn" onclick="stepShowcase(-1)">&#8592; Prev</button>
        <button class="btn" id="pauseBtn" onclick="togglePause()">Pause</button>
        <button class="btn" onclick="stepShowcase(1)">Next &#8594;</button>
      </div>
      <button class="btn" onclick="closeShowcase()">Close &#10005;</button>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
const LEADS = {data_json};
let activeFilter = "all";
let activeCat = "";
let searchTerm = "";

function showToast(msg) {{
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => t.classList.remove("show"), 2200);
}}

function copyText(val, label) {{
  if (!val) return;
  navigator.clipboard?.writeText(val).then(() => showToast("Copied " + label + ": " + val));
}}

function animateCounter(el, target) {{
  const dur = 850;
  const start = performance.now();
  function frame(now) {{
    const p = Math.min((now - start) / dur, 1);
    const eased = 1 - Math.pow(1 - p, 3);
    el.textContent = Math.round(target * eased).toLocaleString();
    if (p < 1) requestAnimationFrame(frame);
  }}
  requestAnimationFrame(frame);
}}

function renderKPIs() {{
  const total = LEADS.length;
  const new6m = LEADS.filter(l => l.is_new).length;
  const emails = LEADS.filter(l => l.emails.length > 0).length;
  const hot = LEADS.filter(l => l.segment.includes("No Website (Hot)")).length;
  const cats = new Set(LEADS.map(l => l.group)).size;

  const items = [
    {{ label: "Total Businesses", val: total, sub: "Deduplicated across runs", accent: "#06b6d4" }},
    {{ label: "New Last {lookback_months} Months", val: new6m, sub: total ? Math.round((new6m/total)*100) + "% confirmed/likely new" : "0%", accent: "#10b981" }},
    {{ label: "Has Email (Cold Email)", val: emails, sub: "Ready for email outreach", accent: "#8b5cf6" }},
    {{ label: "No Website (Hot Leads)", val: hot, sub: "Phone/WhatsApp software leads", accent: "#f59e0b" }},
    {{ label: "Categories Covered", val: cats, sub: "Grouped industry verticals", accent: "#ec4899" }},
  ];
  const grid = document.getElementById("kpiGrid");
  grid.innerHTML = items.map((it, i) => `
    <div class="kpi" style="--accent:${{it.accent}}; animation-delay:${{i * 70}}ms">
      <div class="kpi-label">${{it.label}}</div>
      <div class="kpi-val" data-target="${{it.val}}">0</div>
      <div class="kpi-sub">${{it.sub}}</div>
    </div>
  `).join("");
  grid.querySelectorAll(".kpi-val").forEach(el => animateCounter(el, Number(el.dataset.target)));
}}

function renderCharts() {{
  const palette = ["#10b981", "#06b6d4", "#8b5cf6", "#f59e0b", "#ec4899", "#3b82f6", "#14b8a6"];
  const catMap = {{}};
  LEADS.forEach(l => {{
    catMap[l.group] = catMap[l.group] || {{ total: 0, newCount: 0 }};
    catMap[l.group].total++;
    if (l.is_new) catMap[l.group].newCount++;
  }});
  const cats = Object.entries(catMap).sort((a, b) => b[1].total - a[1].total);
  document.getElementById("catCountBadge").textContent = cats.length + " categories";
  const maxC = Math.max(...cats.map(c => c[1].total), 1);
  document.getElementById("catBars").innerHTML = cats.slice(0, 7).map(([name, st], idx) => {{
    const pct = Math.max(6, Math.round((st.total / maxC) * 100));
    const col = palette[idx % palette.length];
    return `
      <div class="bar-row">
        <div class="bar-meta">
          <span>${{name}}</span>
          <span style="color:#94a3b8"><strong style="color:#fff">${{st.total}}</strong> (${{st.newCount}} new)</span>
        </div>
        <div class="bar-track">
          <div class="bar-fill" style="width:${{pct}}%; background:linear-gradient(90deg, ${{col}}, #38bdf8); animation-delay:${{idx * 90}}ms"></div>
        </div>
      </div>
    `;
  }}).join("") || '<div style="color:#94a3b8">No data yet</div>';

  // Populate category select
  const sel = document.getElementById("catSelect");
  cats.forEach(([name, st]) => {{
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = `${{name}} (${{st.total}})`;
    sel.appendChild(opt);
  }});

  // Donut Chart
  const emailCnt = LEADS.filter(l => l.emails.length > 0).length;
  const hotCnt = LEADS.filter(l => l.emails.length === 0 && l.phone && !l.website).length;
  const phoneWebCnt = LEADS.filter(l => l.emails.length === 0 && l.phone && l.website).length;
  const otherCnt = Math.max(0, LEADS.length - emailCnt - hotCnt - phoneWebCnt);
  const segs = [
    {{ label: "Has Email", val: emailCnt, color: "#06b6d4" }},
    {{ label: "Phone / No Website (Hot)", val: hotCnt, color: "#f59e0b" }},
    {{ label: "Phone / Web No Email", val: phoneWebCnt, color: "#10b981" }},
    {{ label: "Other", val: otherCnt, color: "#64748b" }},
  ].filter(s => s.val > 0);
  const total = Math.max(LEADS.length, 1);
  const r = 56, circ = 2 * Math.PI * r;
  let offset = 0;
  const circles = segs.map(s => {{
    const len = (s.val / total) * circ;
    const dash = `${{len}} ${{circ - len}}`;
    const el = `<circle cx="75" cy="75" r="${{r}}" fill="none" stroke="${{s.color}}" stroke-width="18" stroke-dasharray="${{dash}}" stroke-dashoffset="${{-offset}}" stroke-linecap="butt" />`;
    offset += len;
    return el;
  }}).join("");

  document.getElementById("donutWrap").innerHTML = `
    <svg width="150" height="150" viewBox="0 0 150 150" style="transform:rotate(-90deg)">
      <circle cx="75" cy="75" r="${{r}}" fill="none" stroke="rgba(148,163,184,0.12)" stroke-width="18" />
      ${{circles}}
    </svg>
    <div class="donut-legend">
      ${{segs.map(s => `
        <div class="legend-item">
          <span class="legend-left"><span class="legend-dot" style="background:${{s.color}}"></span>${{s.label}}</span>
          <strong>${{s.val}}</strong>
        </div>
      `).join("")}}
    </div>
  `;

  // Geo Map Scatter
  const geoLeads = LEADS.filter(l => typeof l.lat === "number" && typeof l.lng === "number");
  const geoBox = document.getElementById("geoBox");
  const tip = document.getElementById("geoTip");
  if (geoLeads.length > 0) {{
    const lats = geoLeads.map(l => l.lat), lngs = geoLeads.map(l => l.lng);
    const minLat = Math.min(...lats), maxLat = Math.max(...lats);
    const minLng = Math.min(...lngs), maxLng = Math.max(...lngs);
    const spanLat = Math.max(maxLat - minLat, 0.008);
    const spanLng = Math.max(maxLng - minLng, 0.008);
    geoLeads.forEach(l => {{
      const x = 10 + ((l.lng - minLng) / spanLng) * 80;
      const y = 78 - ((l.lat - minLat) / spanLat) * 62;
      const pin = document.createElement("div");
      pin.className = "geo-pin" + (l.is_new ? " new" : "");
      pin.style.left = x + "%";
      pin.style.top = y + "%";
      pin.style.background = l.is_new ? "#10b981" : (l.emails.length ? "#06b6d4" : "#f59e0b");
      pin.onmouseenter = () => {{
        tip.innerHTML = `<strong>${{escapeHtml(l.name)}}</strong> &bull; ${{escapeHtml(l.freshness_status)}} &bull; ${{escapeHtml(l.phone || "No phone")}}`;
      }};
      geoBox.appendChild(pin);
    }});
  }}
}}

function escapeHtml(s) {{
  return String(s || "").replace(/[&<>"']/g, m => ({{ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;" }}[m]));
}}

function getFiltered() {{
  return LEADS.filter(l => {{
    if (activeFilter === "new6m" && !l.is_new) return false;
    if (activeFilter === "email" && l.emails.length === 0) return false;
    if (activeFilter === "hot" && !(l.emails.length === 0 && l.phone)) return false;
    if (activeCat && l.group !== activeCat) return false;
    if (searchTerm) {{
      const hay = (l.name + " " + l.category + " " + l.phone + " " + l.emails.join(" ") + " " + l.address + " " + l.query).toLowerCase();
      if (!hay.includes(searchTerm)) return false;
    }}
    return true;
  }});
}}

function renderCards() {{
  const list = getFiltered();
  const grid = document.getElementById("cardsGrid");
  if (!list.length) {{
    grid.innerHTML = '<div class="panel" style="grid-column:1/-1; text-align:center; color:#94a3b8; padding:42px;">No leads match the current filters.</div>';
    return;
  }}
  grid.innerHTML = list.map((l, idx) => {{
    const isHot = l.segment.includes("No Website (Hot)");
    const cls = l.is_new ? "is-new" : (isHot ? "is-hot" : "");
    const scoreCol = l.freshness_score >= 75 ? "#10b981" : (l.freshness_score >= 45 ? "#f59e0b" : "#64748b");
    const waDigits = l.phone_norm || (l.phone || "").replace(/\\D/g, "");
    return `
      <article class="lead-card ${{cls}}" style="animation-delay:${{Math.min(idx * 35, 420)}}ms">
        <div class="lead-top">
          <div>
            <div class="lead-name">${{escapeHtml(l.name)}}</div>
            <div class="lead-cat">${{escapeHtml(l.category || l.group)}} &bull; &#9733; ${{l.rating || "N/A"}} (${{l.reviews}} reviews)</div>
          </div>
        </div>
        <div class="badges">
          <span class="badge ${{l.is_new ? 'b-new' : 'b-est'}}">${{escapeHtml(l.freshness_status)}}</span>
          ${{l.emails.length ? '<span class="badge b-email">Has Email</span>' : ''}}
          ${{isHot ? '<span class="badge b-hot">No Website (Hot)</span>' : ''}}
        </div>
        <div class="freshness-bar-wrap" title="${{escapeHtml(l.freshness_reason)}}">
          <span>Freshness ${{l.freshness_score}}%</span>
          <div class="freshness-track"><div class="freshness-fill" style="width:${{l.freshness_score}}%; background:${{scoreCol}}"></div></div>
        </div>
        <div class="lead-info">
          <div style="font-size:0.78rem; color:#94a3b8">${{escapeHtml(l.freshness_reason)}}</div>
          ${{l.emails.length ? `<div>&#9993; <strong>${{escapeHtml(l.emails.join(", "))}}</strong></div>` : ""}}
          ${{l.phone ? `<div>&#128222; ${{escapeHtml(l.phone)}}</div>` : ""}}
          ${{l.website ? `<div>&#127760; <a href="${{escapeHtml(l.website)}}" target="_blank" rel="noopener">${{escapeHtml(l.website)}}</a></div>` : '<div style="color:#fbbf24">&#9889; No website listed — ideal web/app prospect</div>'}}
          ${{l.address ? `<div style="color:#94a3b8; font-size:0.8rem">&#128205; ${{escapeHtml(l.address)}}</div>` : ""}}
        </div>
        <div class="lead-actions">
          ${{l.emails.length ? `<button class="act-btn" onclick="copyText('${{escapeHtml(l.emails[0])}}', 'email')">Copy Email</button>` : ""}}
          ${{l.phone ? `<button class="act-btn" onclick="copyText('${{escapeHtml(l.phone)}}', 'phone')">Copy Phone</button>` : ""}}
          ${{waDigits ? `<a class="act-btn act-wa" href="https://wa.me/${{waDigits}}" target="_blank" rel="noopener">WhatsApp</a>` : ""}}
          ${{l.maps_link ? `<a class="act-btn" href="${{escapeHtml(l.maps_link)}}" target="_blank" rel="noopener">Maps &#8599;</a>` : ""}}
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
  a.href = URL.createObjectURL(blob);
  a.download = "leads_filtered.csv";
  a.click();
}}

// Animated Showcase Presentation Mode
let scIdx = 0, scPaused = false, scTimer = null, scList = [];
function openShowcase() {{
  scList = getFiltered();
  if (!scList.length) {{ showToast("No leads to showcase"); return; }}
  scIdx = 0; scPaused = false;
  document.getElementById("pauseBtn").textContent = "Pause";
  document.getElementById("showcaseOverlay").classList.add("open");
  renderShowcaseSlide();
}}
function closeShowcase() {{
  clearInterval(scTimer);
  document.getElementById("showcaseOverlay").classList.remove("open");
}}
function togglePause() {{
  scPaused = !scPaused;
  document.getElementById("pauseBtn").textContent = scPaused ? "Resume" : "Pause";
}}
function stepShowcase(dir) {{
  scIdx = (scIdx + dir + scList.length) % scList.length;
  renderShowcaseSlide();
}}
function renderShowcaseSlide() {{
  clearInterval(scTimer);
  const l = scList[scIdx];
  const bar = document.getElementById("showcaseBar");
  bar.style.width = "0%";
  document.getElementById("showcaseContent").innerHTML = `
    <div style="animation:fadeUp 0.4s ease">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
        <span class="badge ${{l.is_new ? 'b-new' : 'b-est'}}">${{escapeHtml(l.freshness_status)}} &bull; Score ${{l.freshness_score}}%</span>
        <span style="color:#94a3b8; font-size:0.85rem">Lead ${{scIdx + 1}} of ${{scList.length}}</span>
      </div>
      <h2 style="font-size:1.75rem; margin-bottom:6px; color:#fff">${{escapeHtml(l.name)}}</h2>
      <div style="color:#38bdf8; font-weight:600; margin-bottom:16px">${{escapeHtml(l.category || l.group)}} &bull; &#9733; ${{l.rating || "N/A"}} (${{l.reviews}} reviews)</div>
      <div style="background:rgba(15,23,42,0.75); border:1px solid rgba(148,163,184,0.16); border-radius:14px; padding:16px; display:grid; gap:10px; font-size:0.95rem">
        <div><strong>Freshness Signal:</strong> <span style="color:#34d399">${{escapeHtml(l.freshness_reason)}}</span></div>
        <div><strong>Email(s):</strong> ${{escapeHtml(l.emails.join(", ") || "None found")}}</div>
        <div><strong>Phone:</strong> ${{escapeHtml(l.phone || "None")}}</div>
        <div><strong>Website:</strong> ${{escapeHtml(l.website || "No Website — Hot Software-House Lead")}}</div>
        <div><strong>Address:</strong> ${{escapeHtml(l.address || "—")}}</div>
      </div>
    </div>
  `;
  let pct = 0;
  scTimer = setInterval(() => {{
    if (scPaused) return;
    pct += 2.5;
    bar.style.width = pct + "%";
    if (pct >= 100) stepShowcase(1);
  }}, 120);
}}

document.querySelectorAll("#filterPills .pill").forEach(btn => {{
  btn.onclick = () => {{
    document.querySelectorAll("#filterPills .pill").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    activeFilter = btn.dataset.filter;
    renderCards();
  }};
}});
document.getElementById("catSelect").onchange = e => {{ activeCat = e.target.value; renderCards(); }};
document.getElementById("searchInput").oninput = e => {{ searchTerm = e.target.value.trim().toLowerCase(); renderCards(); }};

renderKPIs();
renderCharts();
renderCards();
</script>
</body>
</html>
"""
    output_path.write_text(html, encoding="utf-8")
    return output_path
