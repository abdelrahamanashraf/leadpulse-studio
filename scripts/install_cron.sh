#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${DIR}/.venv/bin/python"
RUNNER="${DIR}/scripts/run_daily.py"
CRON_SCHEDULE="${1:-0 9,15,21 * * *}"
MARKER="# make-leads-daily-scraper"

CRON_LINE="${CRON_SCHEDULE} \"${PYTHON_BIN}\" \"${RUNNER}\" >> \"${DIR}/logs/cron.log\" 2>&1 ${MARKER}"

if [[ "${1:-}" == "--remove" ]]; then
  (crontab -l 2>/dev/null | grep -v "${MARKER}" || true) | crontab -
  echo "Removed daily cron job."
  exit 0
fi

(
  crontab -l 2>/dev/null | grep -v "${MARKER}" || true
  echo "${CRON_LINE}"
) | crontab -

echo "Installed daily cron job (${CRON_SCHEDULE}):"
crontab -l | grep "${MARKER}"
