#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/desktop"
cd "$DIR"

if [ ! -d ".venv" ]; then
  echo "⚙️  Creating Python virtual environment..."
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -r requirements.txt
fi

echo "🚀 Launching Ta'reeb Live (تعريب لايف)..."
exec .venv/bin/python3 run_desktop.py --open-browser "$@"
