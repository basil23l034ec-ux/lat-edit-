const API_BASE_URL = '';

async function fetchProducts() {
    const response = await fetch(`${API_BASE_URL}/products`);
    return await response.json();
}

async function fetchCart() {
    const response = await fetch(`${API_BASE_URL}/cart`);
    return await response.json();
}

async function fetchWallet() {
    const response = await fetch(`${API_BASE_URL}/api/wallet`);
    return await response.json();
}

async function fetchCheckoutData() {
    const response = await fetch(`${API_BASE_URL}/api/checkout`);
    return await response.json();
}

async function scanItem(uid) {
    const response = await fetch(`${API_BASE_URL}/rfid`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ uid }),
    });
    return await response.json();
}

async function removeItem(uid) {
    const response = await fetch(`${API_BASE_URL}/cart/remove`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ uid }),
    });
    return await response.json();
}

async function checkout(discountPercent = 0) {
    const response = await fetch(`${API_BASE_URL}/checkout`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ discount: discountPercent })
    });
    return await response.json();
}

async function addWalletFunds(amount) {
    const response = await fetch(`${API_BASE_URL}/api/wallet/add`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ amount })
    });
    return await response.json();
}

async function payWithWallet(amount) {
    const response = await fetch(`${API_BASE_URL}/api/wallet/pay`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ amount })
    });
    return await response.json();
}

async function fetchSettings() {
    const response = await fetch(`${API_BASE_URL}/api/settings`);
    return await response.json();
}
