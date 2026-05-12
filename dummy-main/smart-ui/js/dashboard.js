document.addEventListener("DOMContentLoaded", () => {
    const urlParams = new URLSearchParams(window.location.search);
    const uiLanguage = urlParams.get("lang") || localStorage.getItem("selectedLanguage") || "en";
    localStorage.setItem("selectedLanguage", uiLanguage);
    
    const connStatusPill = document.getElementById("conn-status-pill");
    const btnToggleConnect = document.getElementById("btn-toggle-connect");
    const btnStopCamera = document.getElementById("btn-stop-camera");
    const btnFollowReady = document.getElementById("btn-follow-ready");
    const btnStopInline = document.getElementById("btn-stop-inline");
    const inlineConnectStatus = document.getElementById("inline-connect-status");
    const cameraStatusChip = document.getElementById("camera-status-chip");
    const followReadyCardText = document.getElementById("ready-card-text");
    const floatingDock = document.getElementById("floating-camera-dock");
    const dockVideoFeed = document.getElementById("dock-video-feed");
    const dockTitle = document.getElementById("dock-title");
    const dockChip = document.getElementById("dock-chip");
    const dockSubtitle = document.getElementById("dock-subtitle");
    const btnExpandDock = document.getElementById("btn-expand-dock");
    const btnMinimizeRobot = document.getElementById("btn-minimize-robot");
    const btnDockFollow = document.getElementById("btn-dock-follow");
    const btnDockStop = document.getElementById("btn-dock-stop");
    const btnPersonDetect = document.getElementById("btn-person-detect");
    const btnClearLock = document.getElementById("btn-clear-lock");
    const btnCsrtMode = document.getElementById("btn-csrt-mode");
    const btnColorMode = document.getElementById("btn-color-mode");
    const btnCenterLock = document.getElementById("btn-center-lock");
    const badgeCameraState = document.getElementById("badge-camera-state");
    const badgeLockState = document.getElementById("badge-lock-state");
    const badgeFollowState = document.getElementById("badge-follow-state");
    let cartPoller = null;
    let robotPoller = null;
    let manualLockMode = "csrt";
    const mobileVoiceMessages = {
        en: "System connected. Ready to follow you.",
        hi: "सिस्टम जुड़ गया है। आपके पीछे चलने के लिए तैयार है।",
        ta: "அமைப்பு இணைக்கப்பட்டது. உங்களை பின்தொடர தயாராக உள்ளது.",
        te: "సిస్టమ్ కనెక్ట్ అయింది. మిమ్మల్ని అనుసరించడానికి సిద్ధంగా ఉంది.",
        kn: "ವ್ಯವಸ್ಥೆ ಸಂಪರ್ಕಗೊಂಡಿದೆ. ನಿಮ್ಮನ್ನು ಅನುಸರಿಸಲು ಸಿದ್ಧವಾಗಿದೆ.",
        ml: "സിസ്റ്റം ബന്ധിപ്പിച്ചു. നിങ്ങളെ പിന്തുടരാൻ തയ്യാറാണ്.",
    };
    const mobileVoiceLangMap = {
        en: "en-US",
        hi: "hi-IN",
        ta: "ta-IN",
        te: "te-IN",
        kn: "kn-IN",
        ml: "ml-IN",
    };

    console.log("[DASHBOARD] Initializing...");

    refreshCart();

    const refreshVisibleCart = () => {
        if (!document.hidden) {
            refreshCart();
        }
    };

    cartPoller = setInterval(refreshVisibleCart, 5000);

    const getVideoFeedUrl = () => "/robot/video?" + new Date().getTime();
    const robotPost = async (path, body = null) => {
        const options = { method: "POST", headers: {} };
        if (body) {
            options.headers["Content-Type"] = "application/json";
            options.body = JSON.stringify(body);
        }
        const res = await fetch(path, options);
        const data = await res.json();
        if (!res.ok) {
            throw new Error(data.message || `Robot request failed: ${res.status}`);
        }
        return data;
    };

    const syncRobotBadges = (state = {}) => {
        if (badgeCameraState) badgeCameraState.textContent = `Camera: ${state.camera_on ? "On" : "Off"}`;
        if (badgeLockState) {
            const confidence = Math.round((state.lock_confidence || 0) * 100);
            badgeLockState.textContent = `Lock: ${state.target_locked ? `${state.target_source || "locked"} ${confidence}%` : "None"}`;
        }
        if (badgeFollowState) badgeFollowState.textContent = `Follow: ${state.follow_enabled ? "On" : "Off"}`;
    };

    const setManualLockMode = (mode) => {
        manualLockMode = mode;
        btnCsrtMode?.classList.toggle("active-lock-mode", mode === "csrt");
        btnColorMode?.classList.toggle("active-lock-mode", mode === "color");
        setStatusMessage(mode === "color" ? "Status: Color mode. Tap the color to follow." : "Status: CSRT mode. Tap the person to lock.");
    };

    const updateTrackingCopy = (state = {}) => {
        if (dockChip) {
            dockChip.textContent = state.follow_enabled ? "Following" : (state.target_locked ? "Target locked" : "Live tracking");
        }
        if (dockTitle) {
            if (state.follow_enabled) {
                dockTitle.textContent = "Following target";
            } else if (state.target_locked) {
                dockTitle.textContent = "Target selected";
            } else if (state.camera_on) {
                dockTitle.textContent = "Live tracking view";
            } else {
                dockTitle.textContent = "Ready to follow";
            }
        }
    };

    const speakMobileReady = () => {
        if (!("speechSynthesis" in window)) return;
        const utterance = new SpeechSynthesisUtterance(mobileVoiceMessages[uiLanguage] || mobileVoiceMessages.en);
        utterance.lang = mobileVoiceLangMap[uiLanguage] || "en-US";
        utterance.rate = 0.95;
        utterance.pitch = 1.0;
        utterance.volume = 1.0;
        window.speechSynthesis.cancel();
        window.speechSynthesis.speak(utterance);
    };

    const setStatusMessage = (message) => {
        const status = document.getElementById("robot-status-text");
        if (status) status.textContent = message;
        if (followReadyCardText) followReadyCardText.textContent = message.replace(/^Status:\s*/i, "");
        if (dockSubtitle) dockSubtitle.textContent = message.replace(/^Status:\s*/i, "");
    };

    const syncRobotStatus = async () => {
        try {
            const res = await fetch("/robot/status");
            const state = await res.json();
            syncRobotBadges(state);
            updateTrackingCopy(state);
            if (state.status) setStatusMessage(`Status: ${state.status}`);
        } catch (err) {
            console.error(err);
        }
    };

    const showRobotModal = () => {
        const robotModal = document.getElementById("robot-modal");
        if (robotModal) {
            robotModal.style.display = "flex";
            const videoFeed = document.getElementById("robot-video-feed");
            if (videoFeed) {
                videoFeed.src = getVideoFeedUrl();
            }
        }
    };

    const hideFloatingDock = () => {
        floatingDock?.classList.add("hidden-dock");
        if (dockVideoFeed) {
            dockVideoFeed.src = "";
        }
    };

    const showFloatingDock = () => {
        if (dockVideoFeed) {
            dockVideoFeed.src = getVideoFeedUrl();
        }
        floatingDock?.classList.remove("hidden-dock");
    };

    const closeRobotModal = (setStopped = true) => {
        const robotModal = document.getElementById("robot-modal");
        if (robotModal) robotModal.style.display = "none";
        const videoFeed = document.getElementById("robot-video-feed");
        if (videoFeed) videoFeed.src = "";
        if (setStopped) {
            setStatusMessage("Status: Camera stopped");
        }
    };

    const enableReadyToFollow = async () => {
        await robotPost(`/robot/start_follow?lang=${encodeURIComponent(uiLanguage)}`);
        await setCameraState('on', { lang: uiLanguage });
        closeRobotModal(false);
        showFloatingDock();
        speakMobileReady();
        await syncRobotStatus();
    };

    const stopAllUi = async () => {
        try { await robotPost(`/robot/stop_follow?lang=${encodeURIComponent(uiLanguage)}`); } catch (err) {}
        try { await robotPost(`/robot/camera/stop?lang=${encodeURIComponent(uiLanguage)}`); } catch (err) {}
        await setCameraState('off', { lang: uiLanguage });
        await emergencyStop();
        closeRobotModal(false);
        hideFloatingDock();
        setStatusMessage("Status: Camera stopped");
        syncRobotBadges({ camera_on: false, target_locked: false, target_source: "none", follow_enabled: false });
    };

    btnToggleConnect?.addEventListener("click", async () => {
        await connectSystem({ lang: uiLanguage });
        await setCameraState('on', { lang: uiLanguage });
        try { await robotPost(`/robot/camera/start?lang=${encodeURIComponent(uiLanguage)}`); } catch (err) { console.error(err); }
        showRobotModal();
        hideFloatingDock();
        setStatusMessage("Status: Tracking is on. Tap the person you want to follow.");
        speakMobileReady();
        await syncRobotStatus();
    });

    btnStopCamera?.addEventListener("click", async () => {
        await stopAllUi();
    });

    document.getElementById("btn-close-robot")?.addEventListener("click", closeRobotModal);
    btnMinimizeRobot?.addEventListener("click", () => {
        closeRobotModal(false);
        showFloatingDock();
    });
    btnExpandDock?.addEventListener("click", () => {
        showRobotModal();
        setStatusMessage("Status: Tracking is on");
    });

    document.getElementById("btn-robot-follow")?.addEventListener("click", async () => {
        try {
            await robotPost(`/robot/camera/start?lang=${encodeURIComponent(uiLanguage)}`);
            await setCameraState('on', { lang: uiLanguage });
            speakMobileReady();
            await syncRobotStatus();
        } catch (err) {
            setStatusMessage(`Status: ${err.message}`);
        }
    });

    document.getElementById("btn-robot-stop")?.addEventListener("click", async () => {
        await stopAllUi();
    });

    btnFollowReady?.addEventListener("click", enableReadyToFollow);
    btnDockFollow?.addEventListener("click", enableReadyToFollow);
    btnStopInline?.addEventListener("click", stopAllUi);
    btnDockStop?.addEventListener("click", stopAllUi);
    btnPersonDetect?.addEventListener("click", async () => {
        try {
            await robotPost("/robot/detect_person", { lang: uiLanguage });
            showFloatingDock();
            await syncRobotStatus();
        } catch (err) {
            setStatusMessage(`Status: ${err.message}`);
        }
    });
    btnCsrtMode?.addEventListener("click", () => setManualLockMode("csrt"));
    btnColorMode?.addEventListener("click", () => setManualLockMode("color"));
    btnCenterLock?.addEventListener("click", async () => {
        try {
            await robotPost("/robot/center_lock", { lang: uiLanguage });
            showFloatingDock();
            await syncRobotStatus();
        } catch (err) {
            setStatusMessage(`Status: ${err.message}`);
        }
    });
    btnClearLock?.addEventListener("click", async () => {
        try {
            await robotPost("/robot/unlock");
            await syncRobotStatus();
        } catch (err) {
            setStatusMessage(`Status: ${err.message}`);
        }
    });

    document.getElementById("robot-video-feed")?.addEventListener("click", async (event) => {
        const rect = event.currentTarget.getBoundingClientRect();
        const x = (event.clientX - rect.left) / rect.width;
        const y = (event.clientY - rect.top) / rect.height;
        try {
            await robotPost("/robot/manual_lock", { x, y, mode: manualLockMode, lang: uiLanguage });
            showFloatingDock();
            await syncRobotStatus();
        } catch (err) {
            setStatusMessage(`Status: ${err.message}`);
        }
    });

    document.querySelectorAll(".robot-override").forEach(btn => {
        btn.addEventListener("mousedown", async (e) => {
            const cmd = e.currentTarget.getAttribute("data-cmd");
            try { await fetch('/robot/' + cmd); } catch(err) {}
            setStatusMessage("Status: Manual " + cmd.toUpperCase());
        });
        const stopMoving = async () => {
            try { await fetch('/robot/stop'); } catch(err) {}
            await syncRobotStatus();
        };
        btn.addEventListener("mouseup", stopMoving);
        btn.addEventListener("mouseleave", stopMoving);
        btn.addEventListener("touchend", stopMoving);
    });

    window.addEventListener("systemStateChanged", (e) => {
        const state = e.detail;
        console.log("[STATE] Updated:", state);
        
        if(connStatusPill) {
            connStatusPill.textContent = state.connected ? "CONNECTED" : "DISCONNECTED";
            connStatusPill.className = state.connected ? "status-pill" : "status-pill disconnected";
        }
        if(btnToggleConnect) {
            btnToggleConnect.innerHTML = state.connected ? '<i class="fas fa-circle-check"></i> Tracking Ready' : '<i class="fas fa-camera"></i> Tracking On';
            btnToggleConnect.style.background = state.connected ? "var(--success-light)" : "transparent";
            btnToggleConnect.style.color = state.connected ? "var(--success)" : "var(--primary)";
            btnToggleConnect.style.borderColor = state.connected ? "var(--success-light)" : "var(--primary)";
        }
        if(inlineConnectStatus) {
            inlineConnectStatus.textContent = state.connected ? "Linked" : "Waiting";
            inlineConnectStatus.className = state.connected ? "status-chip" : "status-chip status-chip-neutral";
        }
        if(cameraStatusChip) {
            cameraStatusChip.textContent = state.camera ? "On" : "Off";
            cameraStatusChip.className = state.camera ? "status-chip" : "status-chip status-chip-neutral";
        }
        if (followReadyCardText && !state.camera) {
            followReadyCardText.textContent = "Turn on the Pi camera to prepare the trolley for follow mode.";
        }
        updateTrackingCopy({
            camera_on: state.camera,
            target_locked: false,
            follow_enabled: false
        });
    });

    robotPoller = setInterval(syncRobotStatus, 1500);
    syncRobotStatus();

    // Payment Modal Logic
    const paymentModal = document.getElementById("payment-modal");
    const paymentModalContent = document.getElementById("payment-modal-content");
    const btnIndexPay = document.getElementById("btn-index-pay");
    const btnCloseModal = document.getElementById("btn-close-modal");

    btnIndexPay?.addEventListener("click", async () => {
        try {
            const wRes = await getBalance();
            if(wRes && typeof wRes.balance !== 'undefined') {
                const balEl = document.getElementById("modal-wallet-bal");
                if(balEl) balEl.textContent = parseFloat(wRes.balance).toFixed(2);
            }
        } catch(e) { console.error(e); }
        
        paymentModal.style.display = "flex";
        setTimeout(() => { paymentModalContent.style.transform = "translateY(0)"; }, 10);
    });

    const hidePaymentModal = () => {
        paymentModalContent.style.transform = "translateY(100%)";
        setTimeout(() => { paymentModal.style.display = "none"; }, 300);
    };

    btnCloseModal?.addEventListener("click", hidePaymentModal);
    
    document.getElementById("pay-opt-upi")?.addEventListener("click", () => {
        alert("UPI QR Code will appear here!");
    });
    
    document.getElementById("pay-opt-card")?.addEventListener("click", () => {
        alert("NFC Terminal / Card Gateway coming soon!");
    });
    
    document.getElementById("pay-opt-wallet")?.addEventListener("click", async () => {
        const totalAmountText = document.getElementById("index-cart-total-pay")?.textContent || "0";
        const totalToPay = parseFloat(totalAmountText);
        
        if (totalToPay <= 0) {
            alert("Cart is empty");
            return hidePaymentModal();
        }
        
        try {
            const payRes = await payNow(totalToPay);
            if (payRes.status === 'success') {
                await checkout();
                hidePaymentModal();
                alert(`Payment successful! Deducted ₹${totalToPay.toFixed(2)} from your Smart Wallet.`);
                await refreshCart();
            } else {
                alert("Payment Failed: " + (payRes.message || "Insufficient Balance"));
            }
        } catch(e) {
            alert("Payment error: " + e.message);
        }
    });

    console.log("[DASHBOARD] Initialization complete");
});

async function refreshCart() {
    console.log("[CART] Refreshing...");
    const res = await fetchCart();
    const cartItemsCont = document.getElementById("cart-items-container");
    const totalPrice = document.getElementById("total-price");
    const cartCount = document.getElementById("cart-count");
    
    if (res && res.items !== undefined && cartItemsCont) {
        cartItemsCont.innerHTML = "";
        let total = res.total || 0;
        let count = 0;
        
        const itemsArray = Object.values(res.items);
        
        console.log(`[CART] Items: ${itemsArray.length}, Total: ${total}`);
        
        if (itemsArray.length === 0) {
            cartItemsCont.innerHTML = "<div class='cart-item' style='justify-content:center; color:var(--text-secondary);'>Cart is empty</div>";
        } else {
            let savings = 0;
            itemsArray.forEach(item => {
                const el = document.createElement("div");
                el.className = "cart-item";
                const p = item.final_price || item.price || 0;
                const originalP = item.price || p;
                const q = item.qty || 1;
                const itemTotal = p * q;
                savings += (originalP - p) * q;
                count += q;
                
                el.innerHTML = `
                    <div class="cart-image"><i class="fas fa-box"></i></div>
                    <div class="cart-item-details">
                        <div class="cart-category">${item.category || "GROCERY"}</div>
                        <div class="cart-name">${item.name || "Item"}</div>
                        <div class="cart-qty-price">
                            <span>Qty: ${q}</span>
                            ${originalP > p ? `<span style="text-decoration:line-through; font-size:0.8em; color:#9ca3af; margin-right:5px">${formatCurrency(originalP * q)}</span>` : ''}
                            <span class="cart-price-large">${formatCurrency(itemTotal)}</span>
                        </div>
                    </div>
                `;
                cartItemsCont.appendChild(el);
            });
            const savedElem = document.getElementById("saved-today-val");
            if(savedElem) savedElem.textContent = formatCurrency(savings);
        }
        
        if(totalPrice) totalPrice.textContent = total.toFixed(2);
        if(cartCount) cartCount.textContent = count;
        
        const btnPay = document.getElementById("btn-index-pay");
        const btnTotal = document.getElementById("index-cart-total-pay");
        if(btnPay && btnTotal){
            if(total > 0){
                btnPay.style.display = "flex";
                btnTotal.textContent = total.toFixed(2);
            } else {
                btnPay.style.display = "none";
            }
        }
        
        console.log(`[CART] Displayed ${count} items, total: ${formatCurrency(total)}`);
    } else {
        console.warn("[CART] Invalid response:", res);
    }
}
