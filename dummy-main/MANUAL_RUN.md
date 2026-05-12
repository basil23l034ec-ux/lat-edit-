# Manual Run Guide

This file explains how to run the project manually, step by step.

## Linux Quick Start (Like Your Example)

```bash
cd /home/basil/Music/dummy-main

# first time only, if venv is not ready
python3 -m venv venv
./venv/bin/pip install -r backend/requirements.txt

# start the full system
./venv/bin/python run_all.py
```

## 1) Open Terminal in Project Folder

```powershell
cd c:\Users\muhammed basil\Music\dummy-main\dummy-main
```

## 2) Create and Activate Virtual Environment (Recommended)

Create venv:

```powershell
python -m venv venv
```

Activate on Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

## 3) Install Dependencies

```powershell
pip install -r backend\requirements.txt
```

## 4) Optional Environment Variable for AI Features

Set API key (current terminal only):

```powershell
$env:GENAI_API_KEY="your_api_key_here"
```

If no valid key is set, AI design endpoints fall back to simulation mode.

## 5) Run Backend Manually (Main Method)

```powershell
python backend\app.py
```

Server starts on:

- `http://localhost:5000`

## 6) Open the App Pages

Customer UI:

- `http://localhost:5000/`

Admin login:

- `http://localhost:5000/admin/login`
- Username: `admin`
- Password: `admin123`

Worker login:

- `http://localhost:5000/worker/login`
- Username: `worker`
- Password: `worker123`

Smart UI static page:

- `http://localhost:5000/smart-ui/index.html`

## 7) Optional: Run Combined Launcher Instead

If you want the combined startup script:

```powershell
python run_all.py
```

This runs on:

- `http://localhost:5001`

## 8) Stop the Server

In the terminal where Flask is running:

- Press `Ctrl + C`

## 9) Raspberry Pi Auto Start and Full-Screen Customer UI

To make the Pi start the full backend automatically and open the customer UI full screen on boot:

```bash
cd /home/basil/dummy-main/dummy-main
chmod +x setup_autostart.sh
./setup_autostart.sh
```

What this does:

- creates a `systemd` service for `run_all.py`
- uses the working `.test-venv`
- opens Chromium in kiosk mode on `http://127.0.0.1:5001/`
- waits for the backend to come up before opening the UI

Useful checks:

```bash
sudo systemctl status smart-trolley.service
sudo journalctl -u smart-trolley.service -f
```

## Notes

- Database file: `backend/database.db` (auto-created/initialized).
- Logs directory: `logs/`.
- If PowerShell blocks script activation, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```
