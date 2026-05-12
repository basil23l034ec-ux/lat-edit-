# Smart Trolley (Dummy Main)

Smart Trolley is a Flask-based retail trolley system with:
- Customer shopping UI
- Admin dashboard
- Worker dashboard
- Smart UI module (wallet, receipts, analytics, connect/tracking controls)
- SQLite-backed product/cart/sales data

## Project Layout

```text
dummy-main/
+-- backend/                 # Flask API, DB helpers, adapters, robot endpoints
+-- customer-frontend/       # Customer-facing UI
+-- admin-frontend/          # Admin dashboard UI
+-- worker-frontend/         # Worker login + inventory operations UI
+-- smart-ui/                # Additional smart web app pages/assets
+-- run_all.py               # Combined launcher (recommended, port 5001)
+-- read_output.py           # Utility to print models_output.txt
+-- logs/                    # Runtime logs (audit etc.)
```

## Requirements

- Python 3.10+
- pip

Install dependencies:

```bash
pip install -r backend/requirements.txt
```

## Environment Variables

Optional (for AI design generation in worker features):

- `GENAI_API_KEY`
  - Supports different providers based on prefix in code:
  - `gsk_...` (Groq path)
  - `nvapi-...` (NVIDIA NIM path)
  - otherwise Gemini path

If no valid key is available, the app falls back to simulation responses.

## Run the Project

Recommended launcher:

```bash
python run_all.py
```

This starts the combined system on `http://localhost:5001` and registers `/robot` endpoints.

Alternative backend entry:

```bash
python backend/app.py
```

This runs the backend on port `5000`.

## Main URLs (when using `run_all.py`)

- Customer UI: `http://localhost:5001/`
- Admin Login: `http://localhost:5001/admin/login`
- Worker Login: `http://localhost:5001/worker/login`
- Smart UI: `http://localhost:5001/smart-ui/index.html`
- Robot API base: `http://localhost:5001/robot`

## Default Credentials

- Admin: `admin` / `admin123`
- Worker: `worker` / `worker123`

## Core API Endpoints

Customer:
- `GET /products`
- `POST /rfid`
- `GET /cart`
- `POST /cart/remove`
- `POST /checkout`
- `GET /promotions`

Admin:
- `POST /api/admin/login`
- `POST /api/admin/logout`
- `GET /admin/data`
- `GET /api/admin/audit`
- `GET /api/admin/alerts`
- `GET /api/admin/trolleys`
- `GET /api/admin/reports/top-products`

Worker:
- `POST /api/worker/login`
- `GET /api/worker/products`
- `POST /api/worker/add-product`
- `POST /api/worker/update-product`
- `POST /api/worker/delete-product`
- `POST /api/worker/settings`

Smart WebApp Adapter (`/webapp/*`):
- `POST /webapp/connect`
- `POST /webapp/sensors`
- `POST /webapp/tracking`
- `POST /webapp/emergency`
- `GET /webapp/wallet`
- `POST /webapp/wallet/add`
- `POST /webapp/wallet/pay`
- `GET /webapp/analytics`
- `GET /webapp/receipts`

Robot Control (`/robot/*`):
- `GET /robot/video`
- `GET /robot/start_follow`
- `GET /robot/stop_follow`
- `GET /robot/forward`
- `GET /robot/left`
- `GET /robot/right`
- `GET /robot/stop`

## Database and Data

- SQLite file: `backend/database.db`
- Auto-initialized on app startup (`db.init_db()`)
- Seeds default products when product table is empty

## Utility Script

Print `models_output.txt` (tries UTF-16 first, then UTF-8):

```bash
python read_output.py
```
