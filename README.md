# LeadPulse Studio — Free Google Maps New Business Finder & Visual Outreach App

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https://github.com/abdelrahamanashraf/leadpulse-studio)
[![Live Visual Report Demo](https://img.shields.io/badge/Live%20Visual%20Demo-GitHub%20Pages-34c759?style=for-the-badge)](https://abdelrahamanashraf.github.io/leadpulse-studio/)

Self-hosted, **100% free** lead-generation web app (iOS Liquid Glass UI) and daily automation pipeline powered by [`gosom/google-maps-scraper`](https://github.com/gosom/google-maps-scraper) (`v1.30.1`). No Google Maps API key or recurring fees required.

## Key Features (v3)
- **Nearby Location Detector & Interactive Street Map**: Use GPS (**Locate Me**) or click anywhere on the Apple-style Light/Dark Leaflet street map to drop a pin, set a `1–20 km` radius circle, see exact `km` distance on every lead, and sort by **Nearest First**.
- **Geo-Grid Deep Sweep (`-grid-bbox` / `-grid-cell`) + Bilingual Scanner**: Breaks Google Maps' ~120-result cap by slicing your selected radius into `1.5 km` grid cells across **English + Arabic** queries (`2x` local coverage), with gentle pacing and a live **Daily Safe IP Budget Meter**.
- **Deep Website Audit, Contact Crawler & Free MX Check**: Flags Social/Directory-only links (`Instagram`, `Facebook`, `Linktree`, `YellowPages`, `Foodics`), crawls `/contact` & `/about` subpages for extra emails and social links, verifies email domains via DNS/MX, and generates a `0–100%` **Opportunity Score** + tailored **Pitch Angle**.
- **Built-in Mini CRM & Bilingual Outreach Composer**: Track lead stages (`New`, `Contacted`, `Replied`, `Meeting`, `Won`, `Skipped`) + notes, and send 1-click personalized **English or Arabic** WhatsApp & cold-email messages.
- **Rich Multi-Format Exports**:
  - `output/leads_visual_report.html` — Standalone iOS Liquid Glass visual report (works offline).
  - `output/leads.xlsx` — 5 formatted tabs + native embedded Excel Bar & Pie charts.
  - `output/*.csv` — Segmented CSVs (`new_last_6_months`, `has_email`, `phone_only_no_website`, `all_leads`).
- **Vercel Ready (`vercel.json` + `api/` + `public/`)**: Full interactive web app, Street Map, Nearby GPS filter, CRM (`localStorage`), live serverless `/api/audit`, and live serverless Excel/CSV/HTML exports work directly on Vercel—plus optional connection to a tunneled local scraper engine.

## Quick Start (Local Full Scraper Mode)

```bash
git clone https://github.com/abdelrahamanashraf/leadpulse-studio.git
cd leadpulse-studio
chmod +x scripts/setup.sh
./scripts/setup.sh

# Launch LeadPulse Studio on http://127.0.0.1:8765
./scripts/start_app.sh
```

## Deploy to Vercel
Click the **Deploy with Vercel** button above (or import `abdelrahamanashraf/leadpulse-studio` in Vercel Dashboard). `vercel.json` automatically configures `public/` for the iOS Liquid Glass frontend and Python serverless functions in `api/audit.py` and `api/export.py`.

## Daily Cron Automation

```bash
./scripts/install_cron.sh             # Default: 9:00 AM daily (0 9 * * *)
./scripts/install_cron.sh "0 10 * * *" # Custom schedule
./scripts/install_cron.sh --remove     # Disable cron
```

## License
MIT
