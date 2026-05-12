#!/bin/bash

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
USER_NAME="${SUDO_USER:-${USER}}"
USER_HOME="$(eval echo "~${USER_NAME}")"
if [[ -x "${PROJECT_DIR}/venv/bin/python" ]]; then
    PYTHON_BIN="${PROJECT_DIR}/venv/bin/python"
elif [[ -x "${PROJECT_DIR}/.test-venv/bin/python" ]]; then
    PYTHON_BIN="${PROJECT_DIR}/.test-venv/bin/python"
else
    PYTHON_BIN="${PROJECT_DIR}/venv/bin/python"
fi
SERVICE_NAME="smart-trolley.service"
AUTOSTART_DIR="${USER_HOME}/.config/autostart"
AUTOSTART_FILE="${AUTOSTART_DIR}/smart-trolley-gui.desktop"
KIOSK_SCRIPT="${PROJECT_DIR}/start_kiosk.sh"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}"
APP_PORT="${SMART_TROLLEY_PORT:-5002}"
APP_URL="http://127.0.0.1:${APP_PORT}/"

if [[ ! -x "${PYTHON_BIN}" ]]; then
    echo "Missing ${PYTHON_BIN}"
    echo "Create the venv first:"
    echo "  python3 -m venv venv"
    echo "  ./venv/bin/pip install -r backend/requirements.txt"
    exit 1
fi

echo "===================================================="
echo " Setting up Smart Trolley boot launch"
echo "===================================================="
echo " Project: ${PROJECT_DIR}"
echo " User:    ${USER_NAME}"
echo " URL:     ${APP_URL}"
echo

mkdir -p "${AUTOSTART_DIR}"

cat > "${KIOSK_SCRIPT}" <<EOF
#!/bin/bash
set -euo pipefail

URL="${APP_URL}"
export DISPLAY="\${DISPLAY:-:0}"
export XAUTHORITY="\${XAUTHORITY:-${USER_HOME}/.Xauthority}"

if command -v chromium-browser >/dev/null 2>&1; then
    BROWSER="chromium-browser"
elif command -v chromium >/dev/null 2>&1; then
    BROWSER="chromium"
else
    exit 1
fi

xset s off || true
xset -dpms || true
xset s noblank || true

until curl -fsS "\${URL}" >/dev/null 2>&1; do
    sleep 2
done

pkill -f "\${BROWSER}.*127.0.0.1:${APP_PORT}/" || true
exec "\${BROWSER}" \\
    --kiosk \\
    --start-fullscreen \\
    --incognito \\
    --no-first-run \\
    --password-store=basic \\
    --use-mock-keychain \\
    --user-data-dir=/tmp/smart-trolley-chromium \\
    --disable-infobars \\
    --noerrdialogs \\
    --disable-session-crashed-bubble \\
    --check-for-update-interval=31536000 \\
    "\${URL}"
EOF
chmod +x "${KIOSK_SCRIPT}"

cat > "${AUTOSTART_FILE}" <<EOF
[Desktop Entry]
Type=Application
Name=Smart Trolley GUI
Comment=Auto-start the Smart Trolley customer UI in full screen
Exec=${KIOSK_SCRIPT}
X-GNOME-Autostart-enabled=true
Terminal=false
EOF

sudo tee "${SERVICE_FILE}" >/dev/null <<EOF
[Unit]
Description=Smart Trolley Full System
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${USER_NAME}
WorkingDirectory=${PROJECT_DIR}
Environment=PYTHONUNBUFFERED=1
Environment=SMART_TROLLEY_ROBOT_URL=http://127.0.0.1:${APP_PORT}
ExecStart=${PYTHON_BIN} ${PROJECT_DIR}/run_all.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable "${SERVICE_NAME}"
sudo systemctl restart "${SERVICE_NAME}"

echo
echo "Boot setup completed."
echo
echo "What will happen on Pi startup:"
echo "  1. ${SERVICE_NAME} starts the full backend on port ${APP_PORT}."
echo "  2. The desktop session launches Chromium in kiosk mode."
echo "  3. The customer UI opens full screen automatically."
echo
echo "Useful commands:"
echo "  sudo systemctl status ${SERVICE_NAME}"
echo "  sudo journalctl -u ${SERVICE_NAME} -f"
echo "  systemctl --user restart graphical-session.target  # optional desktop restart"
