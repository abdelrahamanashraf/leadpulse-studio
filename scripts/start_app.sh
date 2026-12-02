#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${1:-8765}"

echo "Launching LeadPulse Studio on http://127.0.0.1:${PORT}"
exec "${DIR}/.venv/bin/python" "${DIR}/app/server.py" --host 127.0.0.1 --port "${PORT}"
