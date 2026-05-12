from flask import Flask
from webapp_adapter import webapp_bp
import os
import sys

# Ensure the backend module paths work correctly
# We add the root folder to path so `from backend...` works 
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

app = Flask(__name__)

# Mock fallback for CORS so you don't need to install anything extra
try:
    from flask_cors import CORS
    CORS(app)
    print("✅ CORS is enabled via flask-cors.")
except ImportError:
    print("⚠️ Warning: flask-cors not installed. Using manual CORS fallback headers.")
    @app.after_request
    def add_cors_headers(response):
        response.headers['Access-Control-Allow-Origin'] = '*'
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type,Authorization'
        response.headers['Access-Control-Allow-Methods'] = 'GET,PUT,POST,DELETE,OPTIONS'
        return response

# Register our newly created Smart UI adapter
app.register_blueprint(webapp_bp)

@app.route('/')
def home():
    return "<h1>Mock Backend Server is Running!</h1> <p>Open <b>smart-ui/index.html</b> in your browser to test the UI.</p>"

if __name__ == '__main__':
    print("\n" + "="*50)
    print(" 🚀 SMART WEB APP MOCK TEST SERVER 🚀")
    print("="*50)
    print("Listening on:     http://localhost:5000/")
    print("Testing UI Path:  Simply double-click on smart-ui/index.html")
    print("Press CTRL+C to stop.")
    print("="*50 + "\n")
    
    # We run on 5000 to match the JS API_BASE. Make sure your actual app.py isn't running concurrently.
    app.run(host='0.0.0.0', port=5000, debug=True)
