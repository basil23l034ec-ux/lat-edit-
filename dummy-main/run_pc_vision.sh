#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ -x "$(pwd)/venv/bin/python" ]; then
  PYTHON_BIN="$(pwd)/venv/bin/python"
else
  PYTHON_BIN="python3"
  if [ -d "$(pwd)/.deps" ]; then
    export PYTHONPATH="${PYTHONPATH:-}:$(pwd)/.deps"
  fi
fi

export SMART_TROLLEY_MODEL_DIR="${SMART_TROLLEY_MODEL_DIR:-$(pwd)}"
export SMART_TROLLEY_PC_PORT="${SMART_TROLLEY_PC_PORT:-7000}"

"${PYTHON_BIN}" pc_vision_server.py
