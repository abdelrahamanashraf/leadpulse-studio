#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${1:-8080}"

echo "Starting Google Maps Scraper Web UI & REST API on http://127.0.0.1:${PORT}"
exec "${DIR}/bin/google-maps-scraper" -web -addr "127.0.0.1:${PORT}" -data-folder "${DIR}/data/webdata"
