# LeadPulse Studio — Free Google Maps New Business Finder & Visual Exporter

[![Live Visual Report Demo](https://img.shields.io/badge/Live%20Visual%20Demo-GitHub%20Pages-10b981?style=for-the-badge)](https://abdelrahamanashraf.github.io/leadpulse-studio/)

Self-hosted, **100% free** lead-generation web app and daily automation pipeline powered by [`gosom/google-maps-scraper`](https://github.com/gosom/google-maps-scraper) (`v1.30.1`). No Google Maps API key or recurring fees required.

Built to discover **businesses newer than the last 6 months across all categories**, extract phone numbers & website emails, and export both **interactive animated visual reports** and **multi-tab Excel workbooks with embedded charts**.

## Live Animated Visual Report Demo
Explore a live sample of the exported standalone animated HTML report directly on GitHub Pages:
**https://abdelrahamanashraf.github.io/leadpulse-studio/**

## Key Features
- **All-Category New Business Scanner**: 12 built-in industry verticals (Healthcare & Clinics, Real Estate, Food & Beverage, Fitness & Wellness, Beauty & Salons, Auto & Transport, Retail & Boutiques, Education & Training, Tech & Agencies, Hospitality & Hotels, Professional Services, Home & Construction) + custom queries and target cities/districts.
- **Last 6 Months Freshness Detection**: Inspects review history timestamps (`-extra-reviews`) and opening signals to classify businesses as **Confirmed New (≤ 6m)**, **Brand New (0 Reviews)**, **Likely New (≤ 6m)**, or **Established**, with a `0–100%` freshness score.
- **Interactive Animated Web App (`LeadPulse Studio`)**: Live radar progress monitor (SSE), animated KPI counters, clickable category bar chart, outreach donut chart, geo radar pin map, Cards/Table views, one-click WhatsApp/Copy actions, and an **Animated Showcase Mode**.
- **Rich Multi-Format Exports**:
  - `output/leads_visual_report.html` — Zero-dependency standalone animated visual report (works offline, shareable anywhere).
  - `output/leads.xlsx` — 5 formatted tabs (`New Last 6 Months`, `Has Email`, `Phone Only - No Website`, `All Businesses`, and `Visual Dashboard` with native embedded Bar & Pie charts).
  - `output/*.csv` — Clean segmented CSVs for cold email and cold call / WhatsApp outreach.
- **Daily Cron Rotation**: Automatically rotates 1 niche + district query per day to stay safely under ~50–150 leads/day on a single IP without paid proxies.

## Quick Start

```bash
git clone https://github.com/abdelrahamanashraf/leadpulse-studio.git
cd leadpulse-studio
chmod +x scripts/setup.sh
./scripts/setup.sh

# Launch the interactive animated web app on http://127.0.0.1:8765
./scripts/start_app.sh
```

## CLI & Daily Automation Commands

```bash
# Run today's scheduled rotating query manually
".venv/bin/python" scripts/run_daily.py

# Run custom queries with deep freshness check (-extra-reviews)
".venv/bin/python" scripts/run_daily.py --query "real estate agency New Cairo" --depth 2

# Rebuild Excel + Animated Visual HTML + CSVs from saved raw scrapes
".venv/bin/python" scripts/run_daily.py --reprocess

# Install or remove the daily cron schedule (default: 9:00 AM daily)
./scripts/install_cron.sh             # Install (0 9 * * *)
./scripts/install_cron.sh "0 10 * * *" # Custom time
./scripts/install_cron.sh --remove     # Disable cron
```

## License
MIT
