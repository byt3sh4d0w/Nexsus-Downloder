#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "Python 3.10+ was not found on PATH." >&2
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "First run: creating virtual environment..."
  "$PY" -m venv .venv
fi

if [ ! -f ".venv/.deps_torrent_ok" ]; then
  echo "Installing dependencies..."
  ".venv/bin/python" -m pip install --upgrade pip
  if ! ".venv/bin/python" -m pip install -r requirements.txt; then
    echo "Could not install libtorrent for this Python/platform; installing core dependencies..."
    grep -vi '^libtorrent' requirements.txt > ".venv/req_core.txt"
    ".venv/bin/python" -m pip install -r ".venv/req_core.txt"
  fi
  echo ok > ".venv/.deps_torrent_ok"
fi

exec ".venv/bin/python" main.py "$@"
