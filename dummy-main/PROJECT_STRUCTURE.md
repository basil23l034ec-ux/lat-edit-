# Project File Structure

```text
dummy-main/
├── .vscode/
├── admin-frontend/
│   ├── static/
│   │   └── js/
│   │       ├── admin.js
│   │       └── api.js
│   └── templates/
│       ├── admin.html
│       ├── alerts.html
│       ├── customers.html
│       ├── inventory.html
│       ├── logi.html
│       ├── reports.html
│       ├── sales.html
│       ├── settings.html
│       └── trolleys.html
├── backend/
│   ├── analytics.py
│   ├── app.py
│   ├── ble_controller.py
│   ├── config.py
│   ├── database.db
│   ├── db.py
│   ├── debug_api.py
│   ├── debug_crash.py
│   ├── debug_nvidia.py
│   ├── debug_timestamps.py
│   ├── mock_test_server.py
│   ├── receipt.py
│   ├── requirements.txt
│   ├── robot_api.py
│   ├── verify_api.py
│   ├── verify_auth.py
│   ├── verify_delete.py
│   ├── verify_enhancements.py
│   ├── verify_image_edit.py
│   ├── verify_layout.py
│   ├── verify_redesign.py
│   ├── verify_search.py
│   ├── verify_theme.py
│   ├── verify_worker.py
│   ├── wallet.py
│   └── webapp_adapter.py
├── customer-frontend/
│   ├── static/
│   │   ├── css/
│   │   ├── images/
│   │   └── js/
│   └── templates/
│       ├── index.html
│       ├── login_page.html
│       ├── test-spin.html
│       └── welcome.html
├── hardware/
├── logs/
├── smart-ui/
│   ├── css/
│   │   └── styles.css
│   ├── js/
│   │   ├── analytics.js
│   │   ├── control-panel.js
│   │   ├── dashboard.js
│   │   ├── receipt.js
│   │   ├── wallet.js
│   │   └── web_app_mcp.js
│   ├── analytics.html
│   ├── index.html
│   ├── login.html
│   ├── receipt.html
│   └── wallet.html
├── venv/
├── worker-frontend/
│   ├── static/
│   │   ├── worker.css
│   │   └── worker.js
│   └── templates/
│       ├── login.html
│       └── worker.html
├── .gitignore
├── add-spin-wheel.sh
├── debug_models.py
├── MANUAL_RUN.md
├── pip_install.log
├── port5000.txt
├── README.md
├── read_output.py
├── run_all.py
├── run_all_log.txt
├── run_mock_server.bat
├── setup_autostart.sh
├── tunnel.txt
└── tunnel_out.txt
```

## Notes

- This is a practical structure view for development.
- `venv/` is included as present in your project, but it is normally not committed.
