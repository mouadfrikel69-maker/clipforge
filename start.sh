#!/usr/bin/env bash
# ClipForge launcher for macOS and Linux.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "Python 3.9+ is required. Install it from https://www.python.org/downloads/"
  exit 1
fi

if [ ! -d ".venv" ]; then
  echo "Creating virtual environment..."
  "$PYTHON" -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

if [ ! -f ".venv/.installed" ]; then
  echo "Installing dependencies (first run only)..."
  python -m pip install --upgrade pip >/dev/null
  python -m pip install -r requirements.txt
  touch .venv/.installed
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo
  echo "ffmpeg is missing."
  echo "  macOS: brew install ffmpeg"
  echo "  Linux: sudo apt install ffmpeg"
  echo
  exit 1
fi

exec python -m clipforge serve 8000
