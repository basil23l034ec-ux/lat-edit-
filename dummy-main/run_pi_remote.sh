#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "Usage: ./run_pi_remote.sh <PC_IP_OR_HOSTNAME> [PC_PORT]"
  echo "Example: ./run_pi_remote.sh 192.168.1.20 7000"
  exit 1
fi

cd "$(dirname "$0")"

PC_HOST="$1"
PC_PORT="${2:-7000}"

if [ -x "$(pwd)/venv/bin/python" ]; then
  PYTHON_BIN="$(pwd)/venv/bin/python"
else
  PYTHON_BIN="python3"
  if [ -d "$(pwd)/.deps" ]; then
    export PYTHONPATH="${PYTHONPATH:-}:$(pwd)/.deps"
  fi
fi

export SMART_TROLLEY_VISION_MODE="remote"
export SMART_TROLLEY_PC_VISION_URL="http://${PC_HOST}:${PC_PORT}"
export SMART_TROLLEY_REMOTE_TIMEOUT="${SMART_TROLLEY_REMOTE_TIMEOUT:-1.5}"
export SMART_TROLLEY_LIDAR_STOP_M="${SMART_TROLLEY_LIDAR_STOP_M:-0.45}"

"${PYTHON_BIN}" run_all.py
