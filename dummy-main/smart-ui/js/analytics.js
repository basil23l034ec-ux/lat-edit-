document.addEventListener("DOMContentLoaded", async () => {
    
    // Fetch analytics data from backend
    const res = await apiCall('/analytics', 'GET');
    
    const weeklyData = (res && res.weekly) ? res.weekly : [0, 0, 0, 0, 0, 0, 0];
    const monthlyData = (res && res.monthly) ? res.monthly : [0, 0, 0, 0];
    const categoryData = (res && res.categories) ? res.categories : {};

    const weeklyTotal = weeklyData.reduce((a,b) => a+b, 0);
    const monthlyTotal = monthlyData.reduce((a,b) => a+b, 0);

    const wbElem = document.getElementById("weekly-budget-val");
    if(wbElem) wbElem.innerText = `₹${weeklyTotal.toFixed(2)}`;

    const mfElem = document.getElementById("monthly-forecast-val");
    if(mfElem) mfElem.innerText = `₹${monthlyTotal.toFixed(2)}`;

    // Weekly Chart - Bar
    const ctxW = document.getElementById('weeklyChart')?.getContext('2d');
    if(ctxW) {
        new Chart(ctxW, {
            type: 'bar',
            data: {
                labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
                datasets: [{
                    label: 'Spending',
                    data: weeklyData,
                    backgroundColor: '#3b82f6',
                    borderRadius: 6,
                    barPercentage: 0.6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    x: { grid: { display: false }, ticks: { color: '#9ca3af', font: {size: 10} } },
                    y: { display: false, grid: { display: false } }
                }
            }
        });
    }

    // Monthly Chart - Line
    const ctxM = document.getElementById('monthlyChart')?.getContext('2d');
    if(ctxM) {
        // Create gradient
        let gradient = ctxM.createLinearGradient(0, 0, 0, 200);
        gradient.addColorStop(0, 'rgba(59, 130, 246, 0.4)');
        gradient.addColorStop(1, 'rgba(59, 130, 246, 0.0)');

        new Chart(ctxM, {
            type: 'line',
            data: {
                labels: ['Week 1', 'Week 2', 'Week 3', 'This Week'],
                datasets: [{
                    label: 'Trend',
                    data: monthlyData,
                    backgroundColor: gradient,
                    borderColor: '#2563eb',
                    borderWidth: 3,
                    fill: true,
                    tension: 0.4,
                    pointRadius: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    x: { grid: { display: false }, ticks: { color: '#9ca3af', font: {size: 10} } },
                    y: { display: false, grid: { display: false } }
                }
            }
        });
    }

    // Category Chart - Doughnut & List Renderer
    const ctxC = document.getElementById('categoryChart')?.getContext('2d');
    const catKeys = Object.keys(categoryData);
    const catVals = Object.values(categoryData);
    
    // Sort categories from highest spending to lowest
    const sortedCats = catKeys.map((k, i) => ({name: k, total: catVals[i]})).sort((a,b) => b.total - a.total);
    const sortedNames = sortedCats.map(x => x.name);
    const sortedTotals = sortedCats.map(x => x.total);

    const bgColors = ['#2563eb', '#10b981', '#f59e0b', '#8b5cf6', '#a855f7', '#ec4899', '#64748b'];

    if(ctxC && sortedNames.length > 0) {
        new Chart(ctxC, {
            type: 'doughnut',
            data: {
                labels: sortedNames,
                datasets: [{
                    data: sortedTotals,
                    backgroundColor: bgColors.slice(0, sortedNames.length),
                    borderWidth: 2,
                    borderColor: '#ffffff',
                    hoverOffset: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '75%',
                plugins: { 
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                return ' ₹' + parseFloat(context.raw).toFixed(2);
                            }
                        }
                    }
                }
            }
        });
    }

    const catListCont = document.getElementById("category-list");
    if(catListCont) {
        catListCont.innerHTML = "";
        if(sortedCats.length === 0) {
            catListCont.innerHTML = "<div style='color:var(--text-secondary); text-align:center;'>No data available</div>";
        } else {
            sortedCats.forEach((c, idx) => {
                const color = bgColors[idx % bgColors.length];
                const el = document.createElement("div");
                el.style.display = "flex";
                el.style.justifyContent = "space-between";
                el.style.alignItems = "center";
                el.style.padding = "10px";
                el.style.background = "#f8fafc";
                el.style.borderRadius = "12px";
                
                el.innerHTML = `
                    <div style="display:flex; align-items:center; gap:10px;">
                        <div style="width:12px; height:12px; border-radius:3px; background:${color};"></div>
                        <span style="font-weight:600; font-size:0.9rem;">${c.name}</span>
                    </div>
                    <span style="font-weight:700; font-size:0.95rem; color:var(--text-primary);">₹${c.total.toFixed(2)}</span>
                `;
                catListCont.appendChild(el);
            });
        }
    }

});
