#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="1.30.1"

OS="$(uname -s | tr '[:upper:]' '[:lower:]')"
ARCH="$(uname -m)"
case "${ARCH}" in
  x86_64|amd64) ARCH="amd64" ;;
  aarch64|arm64) ARCH="arm64" ;;
  *) echo "Unsupported architecture: ${ARCH}" >&2; exit 1 ;;
esac

mkdir -p "${DIR}/bin" "${DIR}/data/raw" "${DIR}/output" "${DIR}/logs"

echo "1/3 Creating Python virtual environment and installing dependencies..."
python3 -m venv "${DIR}/.venv"
"${DIR}/.venv/bin/pip" install -r "${DIR}/requirements.txt"

BIN_URL="https://github.com/gosom/google-maps-scraper/releases/download/v${VERSION}/google_maps_scraper-${VERSION}-${OS}-${ARCH}"
BIN_DEST="${DIR}/bin/google-maps-scraper"

echo "2/3 Downloading gosom/google-maps-scraper v${VERSION} (${OS}-${ARCH})..."
if command -v curl >/dev/null 2>&1; then
  curl -fL "${BIN_URL}" -o "${BIN_DEST}"
elif command -v wget >/dev/null 2>&1; then
  wget -O "${BIN_DEST}" "${BIN_URL}"
else
  echo "ERROR: Neither curl nor wget is installed." >&2
  exit 1
fi
chmod +x "${BIN_DEST}"

echo "3/3 Making helper scripts executable..."
chmod +x "${DIR}/scripts/"*.sh "${DIR}/scripts/"*.py "${DIR}/app/server.py"

echo ""
echo "Setup complete! Launch the visual web app with:"
echo "  ./scripts/start_app.sh"
