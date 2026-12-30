#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VENV_PY=".venv/bin/python"
if [ ! -x "$VENV_PY" ]; then
  echo "[Lumen] First-time setup: creating isolated .venv and installing core dependencies..."
  PYTHON_BIN="${PYTHON_BIN:-python3}"
  command -v "$PYTHON_BIN" >/dev/null 2>&1 || PYTHON_BIN="python"
  "$PYTHON_BIN" -m venv .venv
  "$VENV_PY" -m pip install --upgrade pip
  "$VENV_PY" -m pip install -r requirements.txt
fi

exec "$VENV_PY" -B run_hub.py --open-browser "$@"
