document.addEventListener("DOMContentLoaded", async () => {
    
    const receiptList = document.getElementById("receipt-list");
    
    if(receiptList) {
        // Fetch receipts from backend
        const res = await apiCall('/receipts', 'GET');
        
        let receipts = [];
        if(Array.isArray(res)) {
            receipts = res;
        }

        receiptList.innerHTML = "";

        if(receipts.length === 0) {
            receiptList.innerHTML = `<div style="text-align:center; padding: 20px; color: var(--text-secondary);">No receipts found</div>`;
            const rtElem = document.getElementById("receipts-total-val");
            if(rtElem) rtElem.innerText = `₹0.00`;
            return;
        }

        let totalSum = 0;
        
        // Reverse array so latest receipts are on top
        const reversedReceipts = receipts.slice().reverse();
        
        // Render actual receipts
        reversedReceipts.forEach((r, idx) => {
            totalSum += parseFloat(r.total) || 0;
            
            // Extract and parse items safely
            let parsedItems = [];
            try {
                if (Array.isArray(r.items)) parsedItems = r.items;
                else if (typeof r.items === 'string') parsedItems = JSON.parse(r.items);
                else if (typeof r.items === 'object' && r.items !== null) parsedItems = Object.values(r.items);
            } catch(e) { console.error("Error parsing items for receipt", r, e); }

            let itemsHtml = '';
            parsedItems.forEach(item => {
                const qty = item.qty || 1;
                const price = item.final_price || item.price || 0;
                itemsHtml += `
                    <div style="display:flex; justify-content:space-between; align-items:center; font-size:0.9rem; padding: 6px 0; border-bottom: 1px solid #f1f5f9; color:var(--text-primary);">
                        <div style="flex:1;">
                            <span style="font-weight:600;">${qty}x</span> ${item.name || 'Item'}
                        </div>
                        <span style="font-weight:600;">₹${(price * qty).toFixed(2)}</span>
                    </div>
                `;
            });

            if(!itemsHtml) itemsHtml = `<div style="font-size:0.85rem; color: #9ca3af; padding: 5px 0;">No items in cart</div>`;

            // Display date
            const rDate = r.timestamp ? new Date(r.timestamp) : new Date();
            const dateParams = { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' };
            const formattedDate = rDate.toLocaleDateString('en-IN', dateParams);
            const rID = r.id || (idx + 100);

            const elWrapper = document.createElement("div");
            elWrapper.className = "receipt-wrapper";
            elWrapper.style.cssText = "background:white; border-radius:20px; margin-bottom:12px; box-shadow:0 2px 8px rgba(0,0,0,0.03); overflow:hidden;";
            
            elWrapper.innerHTML = `
                <div class="activity-item" style="box-shadow:none; margin-bottom:0; cursor:pointer;" onclick="const det = this.nextElementSibling; det.style.display = det.style.display === 'none' ? 'block' : 'none'; const icon = this.querySelector('i.fa-chevron-down, i.fa-chevron-up'); if(icon.classList.contains('fa-chevron-down')){icon.classList.replace('fa-chevron-down','fa-chevron-up');}else{icon.classList.replace('fa-chevron-up','fa-chevron-down');}">
                    <div class="activity-icon icon-blue"><i class="fas fa-file-invoice"></i></div>
                    <div class="activity-details">
                        <div class="activity-title" style="font-size:1.05rem;">${formattedDate.split(',')[0]}</div>
                        <div class="activity-time" style="color:var(--text-secondary); text-transform:none;">Receipt #${rID} &bull; ${formattedDate.split(',')[1]}</div>
                    </div>
                    <div class="activity-amount" style="display:flex; align-items:center; gap:10px;">
                        <span style="font-weight:800; font-size:1.2rem; color:var(--text-primary);">₹${(parseFloat(r.total) || 0).toFixed(2)}</span>
                        <i class="fas fa-chevron-down" style="color:var(--text-secondary); font-size:0.8rem; transition:transform 0.2s;"></i>
                    </div>
                </div>
                <div class="receipt-details" style="display:none; padding:0 18px 18px 18px; background:white;">
                    <div style="border-top:1px dashed #cbd5e1; padding-top:12px;">
                        <div style="font-weight:800; margin-bottom:10px; font-size:0.75rem; color:var(--primary); text-transform:uppercase; letter-spacing:0.5px;">Itemized Bill</div>
                        ${itemsHtml}
                        <div style="display:flex; justify-content:space-between; font-weight:800; font-size:1.1rem; margin-top:10px; padding-top:10px; color:var(--text-primary);">
                           <span>Total Paid</span>
                           <span style="color:var(--success);">₹${(parseFloat(r.total) || 0).toFixed(2)}</span>
                        </div>
                    </div>
                </div>
            `;
            receiptList.appendChild(elWrapper);
        });

        const rtElem = document.getElementById("receipts-total-val");
        if(rtElem) rtElem.innerText = `₹${totalSum.toFixed(2)}`;
    }

});
