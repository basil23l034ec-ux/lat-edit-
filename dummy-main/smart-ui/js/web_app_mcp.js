let systemState = {
    connected: false,
    tracking: false,
    camera: false,
    lidar: false
};

// API Base Configuration
// System runs on port 5001, all frontends use /webapp endpoints
const API_BASE = (() => {
    const protocol = window.location.protocol;
    const hostname = window.location.hostname;
    const port = window.location.port;
    
    console.log(`[API] Current: ${protocol}//${hostname}:${port}`);
    
    // All environments: use /webapp (reverse proxy handles routing)
    return '/webapp';
})();

console.log(`[API] Using base URL: ${API_BASE}`);

async function apiCall(endpoint, method = 'GET', body = null) {
    const options = {
        method,
        headers: {
            'Content-Type': 'application/json'
        }
    };
    if (body) {
        options.body = JSON.stringify(body);
    }
    
    const fullUrl = `${API_BASE}${endpoint}`;
    console.log(`[API] ${method} ${fullUrl}`);
    
    try {
        const response = await fetch(fullUrl, options);
        const data = await response.json();
        console.log(`[API] Response:`, data);
        return data;
    } catch (error) {
        console.error(`API Error on ${endpoint}:`, error);
        return { status: "error", message: error.message };
    }
}

async function connectSystem(body = null) {
    console.log("[SYSTEM] Connecting...");
    const res = await apiCall('/connect', 'POST', body);
    if (res.status === 'success') {
        systemState = res.state;
        updateUI();
        console.log("[SYSTEM] Connected successfully");
    } else {
        console.warn("[SYSTEM] Connection failed:", res);
    }
    return res;
}

async function toggleSensor(sensor) {
    console.log(`[SENSOR] Toggling ${sensor}`);
    const res = await apiCall('/sensors', 'POST', { sensor });
    if (res.status === 'success') {
        systemState = res.state;
        updateUI();
        console.log(`[SENSOR] ${sensor} toggled`);
    }
    return res;
}

async function startTracking() {
    console.log("[TRACKING] Starting...");
    const res = await apiCall('/tracking', 'POST', { action: 'start' });
    if (res.status === 'success') {
        systemState = res.state;
        updateUI();
        console.log("[TRACKING] Started");
    }
    return res;
}

async function stopTracking() {
    console.log("[TRACKING] Stopping...");
    const res = await apiCall('/tracking', 'POST', { action: 'stop' });
    if (res.status === 'success') {
        systemState = res.state;
        updateUI();
        console.log("[TRACKING] Stopped");
    }
    return res;
}

async function emergencyStop() {
    console.log("[EMERGENCY] Stop engaged!");
    const res = await apiCall('/emergency', 'POST');
    if (res.status === 'emergency_stop_engaged') {
        systemState = res.state;
        updateUI();
        console.log("[EMERGENCY] All systems stopped");
    }
    return res;
}

async function setCameraState(action = 'on', extra = {}) {
    const res = await apiCall('/camera', 'POST', { action, ...extra });
    if (res.status === 'success') {
        systemState = res.state;
        updateUI();
    }
    return res;
}

async function fetchCart() {
    const res = await apiCall('/cart', 'GET');
    console.log("[CART] Fetched:", res);
    return res;
}

async function fetchProducts() {
    return await apiCall('/products', 'GET');
}

async function addItem(uid) {
    return await apiCall('/rfid', 'POST', { uid });
}

async function removeItem(uid) {
    return await apiCall('/cart/remove', 'POST', { uid });
}

async function checkout(discount = 0) {
    return await apiCall('/checkout', 'POST', { discount });
}

async function getBalance() {
    return await apiCall('/wallet', 'GET');
}

async function addMoney(amount) {
    return await apiCall('/wallet/add', 'POST', { amount });
}

async function payNow(amount) {
    return await apiCall('/wallet/pay', 'POST', { amount });
}

async function getAnalytics() {
    return await apiCall('/analytics', 'GET');
}

async function getReceipts() {
    return await apiCall('/receipts', 'GET');
}

function updateUI() {
    const event = new CustomEvent("systemStateChanged", { detail: systemState });
    window.dispatchEvent(event);
}

// Utility: Format currency as Indian Rupee
function formatCurrency(amount) {
    return `₹${parseFloat(amount).toFixed(2)}`;
}
