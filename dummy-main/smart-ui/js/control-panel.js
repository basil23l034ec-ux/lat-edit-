document.addEventListener("DOMContentLoaded", () => {
    
    // Elements
    const btnConnect = document.getElementById("btn-connect");
    const btnStartTracking = document.getElementById("btn-start-tracking");
    const btnStopTracking = document.getElementById("btn-stop-tracking");
    const btnToggleCamera = document.getElementById("btn-toggle-camera");
    const btnToggleLidar = document.getElementById("btn-toggle-lidar");
    const btnEmergency = document.getElementById("btn-emergency");
    const btnVoice = document.getElementById("btn-voice");

    // Events
    btnConnect?.addEventListener("click", () => connectSystem());
    btnStartTracking?.addEventListener("click", () => startTracking());
    btnStopTracking?.addEventListener("click", () => stopTracking());
    btnToggleCamera?.addEventListener("click", () => toggleSensor("camera"));
    btnToggleLidar?.addEventListener("click", () => toggleSensor("lidar"));
    
    btnEmergency?.addEventListener("click", () => {
        emergencyStop().then(() => alert("EMERGENCY STOP ENGAGED. System Tracking & Sensors Disabled."));
    });

    btnVoice?.addEventListener("click", () => {
        const msg = new SpeechSynthesisUtterance("Attention! Smart Trolley is moving. Please clear the path.");
        window.speechSynthesis.speak(msg);
        alert("Voice Alert playing.");
    });

    // Handle State changes
    window.addEventListener("systemStateChanged", (e) => {
        const state = e.detail;

        const connStatus = document.getElementById("conn-status");
        if(connStatus) {
            connStatus.textContent = state.connected ? "Connected" : "Disconnected";
            connStatus.className = state.connected ? "connected" : "disconnected";
        }

        const trackStatus = document.getElementById("track-status");
        if(trackStatus) {
            trackStatus.textContent = state.tracking ? "Active Tracking" : "Inactive";
            trackStatus.className = state.tracking ? "active" : "inactive";
        }

        const camStatus = document.getElementById("cam-status");
        if(camStatus) {
            camStatus.textContent = "Camera: " + (state.camera ? "ON" : "OFF");
            camStatus.className = state.camera ? "badge on" : "badge off";
        }

        const lidarStatus = document.getElementById("lidar-status");
        if(lidarStatus) {
            lidarStatus.textContent = "LiDAR: " + (state.lidar ? "ON" : "OFF");
            lidarStatus.className = state.lidar ? "badge on" : "badge off";
        }
    });

    // Poll cart initially
    refreshCart();
    
    // Also simulate polling cart
    setInterval(refreshCart, 5000);
});

async function refreshCart() {
    const res = await fetchCart();
    const cartItems = document.getElementById("cart-items");
    const totalPrice = document.getElementById("total-price");
    
    if (res && res.items && cartItems) {
        cartItems.innerHTML = "";
        let total = 0;
        
        const itemsArray = Object.values(res.items);
        if (itemsArray.length === 0) {
            cartItems.innerHTML = "<p>Cart is empty</p>";
        } else {
            itemsArray.forEach(item => {
                const el = document.createElement("div");
                el.className = "cart-item";
                const priceMatch = item.final_price || item.price || 0;
                const qtyMatch = item.qty || 1;
                el.innerHTML = `<span>${item.name || "Item"} (x${qtyMatch})</span> <span>$${(priceMatch * qtyMatch).toFixed(2)}</span>`;
                cartItems.appendChild(el);
                total += priceMatch * qtyMatch;
            });
        }
        totalPrice.textContent = `$${total.toFixed(2)}`;
    }
}
