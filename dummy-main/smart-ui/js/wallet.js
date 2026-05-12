document.addEventListener("DOMContentLoaded", () => {
    
    const walletBalanceVal = document.getElementById("wallet-balance-val");
    const cartTotalPay = document.getElementById("cart-total-pay");
    const inputAddAmount = document.getElementById("add-amount");
    const btnAddMoney = document.getElementById("btn-add-money");
    const btnPay = document.getElementById("btn-pay");
    const refillMock = document.getElementById("wallet-refill-mock");
    const refillAmt = document.getElementById("wallet-refill-amt");

    let currentCartTotal = 0;

    loadWallet();
    loadCart();
    loadWalletActivities();
    
    // Poll every 2 seconds to sync with customer GUI
    setInterval(() => { loadWallet(); loadCart(); }, 2000);

    async function loadWallet() {
        if(walletBalanceVal) {
            try {
                const res = await getBalance();
                if(res && res.balance !== undefined) {
                    walletBalanceVal.textContent = res.balance.toFixed(2);
                    console.log('[WALLET] Balance:', res.balance);
                } else if(res && res.data && res.data.balance !== undefined) {
                    walletBalanceVal.textContent = res.data.balance.toFixed(2);
                } else {
                    walletBalanceVal.textContent = "0.00";
                }
            } catch(e) {
                console.error('[WALLET] Error:', e.message);
            }
        }
    }

    async function loadCart() {
        try {
            const res = await fetchCart();
            if(res && res.items) {
                let total = 0;
                Object.values(res.items).forEach(item => {
                    total += (item.final_price || item.price || 0) * (item.qty || 1);
                });
                currentCartTotal = total;
                if(cartTotalPay) {
                    cartTotalPay.textContent = total.toFixed(2);
                    console.log('[WALLET] Cart total:', total);
                }
            } else if(res && res.data && res.data.items) {
                let total = 0;
                Object.values(res.data.items).forEach(item => {
                    total += (item.final_price || item.price || 0) * (item.qty || 1);
                });
                currentCartTotal = total;
                if(cartTotalPay) {
                    cartTotalPay.textContent = total.toFixed(2);
                }
            }
        } catch(e) {
            console.error('[WALLET] Cart error:', e.message);
        }
    }

    async function loadWalletActivities() {
        try {
            const res = await apiCall('/receipts', 'GET');
            const actsContainer = document.getElementById("wallet-activities");
            if(actsContainer && Array.isArray(res)) {
                actsContainer.innerHTML = '';
                if(res.length === 0) {
                    actsContainer.innerHTML = `<div style="text-align:center; padding:15px; color:#9ca3af;">No recent activity</div>`;
                    return;
                }
                const top5 = res.slice(-5).reverse();
                top5.forEach(r => {
                    const el = document.createElement("div");
                    el.className = "activity-item";
                    let title = "🛒 Supermarket Purchase";
                    if(r.items && Array.isArray(r.items) && r.items.length > 0) {
                        title = "🛒 " + r.items[0].name + (r.items.length > 1 ? ` & ${r.items.length - 1} more` : '');
                    }
                    el.innerHTML = `
                        <div class="activity-icon icon-blue"><i class="fas fa-shopping-bag"></i></div>
                        <div class="activity-details">
                            <div class="activity-title">${title}</div>
                            <div class="activity-time">${new Date(r.timestamp || new Date()).toLocaleString()}</div>
                        </div>
                        <div class="activity-amount">
                            <div class="activity-price price-negative">-₹${(r.total || 0).toFixed(2)}</div>
                            <div class="activity-status">COMPLETED</div>
                        </div>
                    `;
                    actsContainer.appendChild(el);
                });
            }
        } catch(e) {
            console.error('[WALLET] Acts error:', e.message);
        }
    }

    btnAddMoney?.addEventListener("click", async () => {
        const amt = parseFloat(inputAddAmount.value);
        if(!amt || amt <= 0) {
            alert("Please enter a valid amount.");
            return;
        }

        const res = await addMoney(amt);
        if(res.status === 'success') {
            inputAddAmount.value = "";
            loadWallet();
            // Show new activity
            if(refillMock && refillAmt) {
                refillMock.style.display = 'flex';
                refillAmt.textContent = `+$${amt.toFixed(2)}`;
            }
        } else {
            alert("Failed to add money. " + (res.message || ""));
        }
    });

    btnPay?.addEventListener("click", async () => {
        if(currentCartTotal <= 0) {
            alert("Cart is empty. Nothing to pay.");
            return;
        }

        const res = await payNow(currentCartTotal);
        if(res.status === 'success') {
            alert(`Payment of $${currentCartTotal.toFixed(2)} successful!`);
            loadWallet();
        } else {
            alert("Payment failed: " + (res.message || "Insufficient balance."));
        }
    });

});
