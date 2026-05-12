import os
import sys
import atexit
import subprocess

# Crucial: The original backend app.py expects 'import db' to resolve directly. 
# We must add the backend directory to python's import path.
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), 'backend'))
sys.path.insert(0, BACKEND_DIR)

# Now these imports will work without breaking the original hardware logic!
from backend.app import app
from backend.webapp_adapter import webapp_bp

# 1. Provide CORS just in case someone opens it via double-click index.html instead of the Flask server route
try:
    from flask_cors import CORS
    CORS(app)
except ImportError:
    pass

try:
    from backend.robot_api import robot_bp
    app.register_blueprint(robot_bp, url_prefix='/robot')
    print("✅ Robot API registered at /robot")
except Exception as e:
    print(f"Failed to register Robot API: {e}")


lidar_process = None


def start_direct_lidar_bridge():
    global lidar_process
    enabled = os.environ.get("SMART_TROLLEY_START_DIRECT_LIDAR", "1") != "0"
    port = os.environ.get("SMART_TROLLEY_LIDAR_PORT", "/dev/ttyUSB0")
    if not enabled or not os.path.exists(port):
        return
    script = os.path.join(os.path.dirname(__file__), "hardware", "ydlidar_direct_bridge.py")
    env = os.environ.copy()
    env.setdefault("SMART_TROLLEY_ROBOT_URL", "http://127.0.0.1:5001")
    lidar_process = subprocess.Popen([sys.executable, script], env=env)
    print(f"✅ Direct YDLidar bridge started on {port} (pid {lidar_process.pid})")


def stop_direct_lidar_bridge():
    if lidar_process and lidar_process.poll() is None:
        lidar_process.terminate()


atexit.register(stop_direct_lidar_bridge)

if __name__ == '__main__':
    start_direct_lidar_bridge()
    print("\n" + "="*55)
    print(" [SMART TROLLEY COMBINED FULL SYSTEM STARTED]")
    print("="*55)
    print("ALL FRONTENDS ARE NOW RUNNING SIMULTANEOUSLY:")
    print(" - Customer GUI:  http://localhost:5002/")
    print(" - Worker Node:   http://localhost:5002/worker")
    print(" - Admin Panel:   http://localhost:5002/admin")
    print(" - Smart Web App: http://localhost:5002/smart-ui/index.html")
    print("="*55 + "\n")
    
    # Run the core system on port 5002 to avoid conflicts
    app.run(host='0.0.0.0', port=5002, threaded=True, debug=True, use_reloader=False)
