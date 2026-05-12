#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "Usage: ./setup_pi_remote_autostart.sh <PC_IP_OR_HOSTNAME> [PC_PORT]"
  echo "Example: ./setup_pi_remote_autostart.sh 192.168.1.20 7000"
  exit 1
fi

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
PC_HOST="$1"
PC_PORT="${2:-7000}"
SERVICE_FILE="/etc/systemd/system/smart-trolley-pi.service"

echo "Installing Pi boot service:"
echo "  Project: ${PROJECT_DIR}"
echo "  PC vision server: http://${PC_HOST}:${PC_PORT}"

sudo tee "${SERVICE_FILE}" >/dev/null <<SERVICE
[Unit]
Description=Smart Trolley Pi Hardware Controller
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=${PROJECT_DIR}
Environment=SMART_TROLLEY_VISION_MODE=remote
Environment=SMART_TROLLEY_PC_VISION_URL=http://${PC_HOST}:${PC_PORT}
Environment=SMART_TROLLEY_REMOTE_TIMEOUT=1.5
Environment=SMART_TROLLEY_LIDAR_STOP_M=0.45
ExecStart=${PROJECT_DIR}/run_pi_remote.sh ${PC_HOST} ${PC_PORT}
Restart=always
RestartSec=3
User=${USER}

[Install]
WantedBy=multi-user.target
SERVICE

sudo systemctl daemon-reload
sudo systemctl enable smart-trolley-pi.service
sudo systemctl restart smart-trolley-pi.service

echo
echo "Pi service installed and started."
echo "Check it with:"
echo "  systemctl status smart-trolley-pi.service"
echo "  journalctl -u smart-trolley-pi.service -f"
