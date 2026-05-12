#!/bin/bash
set -euo pipefail

URL="http://127.0.0.1:5002/"
export DISPLAY="${DISPLAY:-:0}"
export XAUTHORITY="${XAUTHORITY:-/home/basil/.Xauthority}"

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

until curl -fsS "${URL}" >/dev/null 2>&1; do
    sleep 2
done

pkill -f "${BROWSER}.*127.0.0.1:5002/" || true
exec "${BROWSER}" \
    --kiosk \
    --start-fullscreen \
    --incognito \
    --no-first-run \
    --password-store=basic \
    --use-mock-keychain \
    --user-data-dir=/tmp/smart-trolley-chromium \
    --disable-infobars \
    --noerrdialogs \
    --disable-session-crashed-bubble \
    --check-for-update-interval=31536000 \
    "${URL}"
