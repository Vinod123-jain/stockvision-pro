/**
 * StockVision Pro — Main Script
 */

// ── SIDEBAR TOGGLE ────────────────────────────────────────────
function toggleSidebar() {
    const sidebar = document.getElementById('sidebar');
    const wrapper = document.getElementById('mainWrapper');
    if (!sidebar) return;
    if (window.innerWidth <= 768) {
        sidebar.classList.toggle('mobile-open');
    } else {
        sidebar.classList.toggle('collapsed');
        wrapper && wrapper.classList.toggle('expanded');
    }
}

// ── GLOBAL SEARCH ─────────────────────────────────────────────
(function () {
    const input   = document.getElementById('globalSearch');
    const results = document.getElementById('searchResults');
    if (!input || !results) return;

    let debTimer = null;

    input.addEventListener('input', () => {
        clearTimeout(debTimer);
        const q = input.value.trim();
        if (q.length < 1) { results.classList.remove('show'); return; }
        debTimer = setTimeout(() => searchStocks(q), 350);
    });

    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
            const q = input.value.trim().toUpperCase();
            if (q) window.location.href = `/stock/${q}`;
        }
        if (e.key === 'Escape') results.classList.remove('show');
    });

    document.addEventListener('click', (e) => {
        if (!input.contains(e.target) && !results.contains(e.target)) {
            results.classList.remove('show');
        }
    });

    async function searchStocks(q) {
        try {
            const resp = await fetch(`/api/search?q=${encodeURIComponent(q)}`);
            const data = await resp.json();
            renderResults(data, q);
        } catch {
            results.classList.remove('show');
        }
    }

    function renderResults(data, q) {
        if (!data.length) {
            results.innerHTML = `<div class="search-result-item text-muted-sv" style="justify-content:center;">
                No results — press Enter to search "${q.toUpperCase()}"</div>`;
        } else {
            results.innerHTML = data.map(s => `
                <a class="search-result-item" href="/stock/${s.symbol}">
                    <div>
                        <div class="search-sym">${s.symbol}</div>
                        <div class="search-name">${s.name || ''}</div>
                    </div>
                    <div class="search-price">${s.price ? s.price.toFixed(2) : '—'}</div>
                </a>`).join('');
        }
        results.classList.add('show');
    }
})();

// ── AUTO-DISMISS FLASH MESSAGES ───────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.flash-alert').forEach(el => {
        setTimeout(() => {
            const bsAlert = bootstrap.Alert.getOrCreateInstance(el);
            bsAlert && bsAlert.close();
        }, 5000);
    });
});

// ── CHART HELPERS ─────────────────────────────────────────────
const CHART_COLORS = {
    accent:  '#38bdf8',
    green:   '#4ade80',
    red:     '#f43f5e',
    yellow:  '#fbbf24',
    purple:  '#818cf8',
    gridLine:'rgba(255,255,255,0.05)',
    tickColor:'#64748b',
};

function chartDefaults() {
    Chart.defaults.color = CHART_COLORS.tickColor;
    Chart.defaults.font.family = "'JetBrains Mono', monospace";
    Chart.defaults.font.size = 11;
}

chartDefaults();

/**
 * Build main price + volume chart on stock_details page
 */
function buildMainChart(canvasId, data, period) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || !data || !data.dates) return;

    const existing = Chart.getChart(ctx);
    if (existing) existing.destroy();

    const len  = data.dates.length;
    const step = Math.max(1, Math.floor(len / 12));

    new Chart(ctx, {
        type: 'line',
        data: {
            labels: data.dates,
            datasets: [
                {
                    label: 'Price',
                    data: data.closes,
                    borderColor: CHART_COLORS.accent,
                    backgroundColor: 'rgba(56,189,248,0.07)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.3,
                    pointRadius: 0,
                    pointHoverRadius: 5,
                    order: 1,
                },
                {
                    label: 'SMA 20',
                    data: data.sma20,
                    borderColor: CHART_COLORS.yellow,
                    borderWidth: 1.5,
                    borderDash: [4, 4],
                    fill: false,
                    tension: 0.3,
                    pointRadius: 0,
                    order: 2,
                },
                {
                    label: 'SMA 50',
                    data: data.sma50,
                    borderColor: CHART_COLORS.purple,
                    borderWidth: 1.5,
                    borderDash: [4, 4],
                    fill: false,
                    tension: 0.3,
                    pointRadius: 0,
                    order: 3,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: { position: 'top', labels: { boxWidth: 12, padding: 16 } },
                tooltip: {
                    backgroundColor: 'rgba(10,22,40,0.92)',
                    borderColor: 'rgba(56,189,248,0.25)',
                    borderWidth: 1,
                    padding: 12,
                    callbacks: {
                        label: ctx => ` ${ctx.dataset.label}: ${ctx.parsed.y != null ? ctx.parsed.y.toFixed(2) : 'N/A'}`,
                    },
                },
            },
            scales: {
                x: {
                    grid: { color: CHART_COLORS.gridLine },
                    ticks: { maxTicksLimit: 10, maxRotation: 0 },
                },
                y: {
                    grid: { color: CHART_COLORS.gridLine },
                    position: 'right',
                    ticks: { callback: v => v.toFixed(0) },
                },
            },
        },
    });
}

/**
 * Volume bar chart
 */
function buildVolumeChart(canvasId, data) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || !data || !data.dates) return;

    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: data.dates,
            datasets: [{
                label: 'Volume',
                data: data.volumes,
                backgroundColor: 'rgba(56,189,248,0.35)',
                borderColor: 'rgba(56,189,248,0.6)',
                borderWidth: 1,
                borderRadius: 2,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: 'rgba(10,22,40,0.92)',
                    borderColor: 'rgba(56,189,248,0.25)',
                    borderWidth: 1,
                    callbacks: {
                        label: ctx => ` Volume: ${(ctx.parsed.y / 1e6).toFixed(2)}M`,
                    },
                },
            },
            scales: {
                x: { grid: { display: false }, ticks: { maxTicksLimit: 8, maxRotation: 0 } },
                y: { grid: { color: CHART_COLORS.gridLine }, ticks: { callback: v => (v / 1e6).toFixed(1) + 'M' } },
            },
        },
    });
}

/**
 * RSI chart
 */
function buildRSIChart(canvasId, data) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || !data) return;

    new Chart(ctx, {
        type: 'line',
        data: {
            labels: data.dates,
            datasets: [
                {
                    label: 'RSI',
                    data: data.rsi,
                    borderColor: CHART_COLORS.purple,
                    borderWidth: 2,
                    fill: false,
                    tension: 0.3,
                    pointRadius: 0,
                },
            ],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                annotation: {},
                tooltip: { backgroundColor: 'rgba(10,22,40,0.92)', borderColor: 'rgba(56,189,248,0.25)', borderWidth: 1 },
            },
            scales: {
                x: { grid: { color: CHART_COLORS.gridLine }, ticks: { maxTicksLimit: 8, maxRotation: 0 } },
                y: {
                    grid: { color: CHART_COLORS.gridLine },
                    min: 0, max: 100,
                    ticks: { stepSize: 25 },
                },
            },
        },
    });
}

/**
 * MACD chart
 */
function buildMACDChart(canvasId, data) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || !data) return;

    new Chart(ctx, {
        type: 'line',
        data: {
            labels: data.dates,
            datasets: [
                {
                    label: 'MACD',
                    data: data.macd,
                    borderColor: CHART_COLORS.accent,
                    borderWidth: 1.5,
                    fill: false,
                    tension: 0.3,
                    pointRadius: 0,
                },
                {
                    label: 'Signal',
                    data: data.signal,
                    borderColor: CHART_COLORS.red,
                    borderWidth: 1.5,
                    fill: false,
                    tension: 0.3,
                    pointRadius: 0,
                },
            ],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            plugins: {
                legend: { position: 'top', labels: { boxWidth: 10, padding: 12 } },
                tooltip: { backgroundColor: 'rgba(10,22,40,0.92)', borderColor: 'rgba(56,189,248,0.25)', borderWidth: 1 },
            },
            scales: {
                x: { grid: { color: CHART_COLORS.gridLine }, ticks: { maxTicksLimit: 8, maxRotation: 0 } },
                y: { grid: { color: CHART_COLORS.gridLine } },
            },
        },
    });
}

/**
 * Compare dual-line chart
 */
function buildCompareChart(canvasId, d1, d2, sym1, sym2) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return;

    // Normalize to 100 base
    const norm = (arr) => {
        const base = arr.find(v => v != null);
        return arr.map(v => v != null && base ? (v / base * 100) : null);
    };

    const dates  = (d1.dates || []).length >= (d2.dates || []).length ? d1.dates : d2.dates;
    const n1     = norm(d1.closes || []);
    const n2     = norm(d2.closes || []);

    new Chart(ctx, {
        type: 'line',
        data: {
            labels: dates,
            datasets: [
                {
                    label: sym1,
                    data: n1,
                    borderColor: CHART_COLORS.accent,
                    borderWidth: 2,
                    fill: false,
                    tension: 0.3,
                    pointRadius: 0,
                },
                {
                    label: sym2,
                    data: n2,
                    borderColor: CHART_COLORS.yellow,
                    borderWidth: 2,
                    fill: false,
                    tension: 0.3,
                    pointRadius: 0,
                },
            ],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: { position: 'top', labels: { boxWidth: 12, padding: 16 } },
                tooltip: {
                    backgroundColor: 'rgba(10,22,40,0.92)',
                    borderColor: 'rgba(56,189,248,0.25)',
                    borderWidth: 1,
                    callbacks: { label: ctx => ` ${ctx.dataset.label}: ${ctx.parsed.y?.toFixed(1)}` },
                },
            },
            scales: {
                x: { grid: { color: CHART_COLORS.gridLine }, ticks: { maxTicksLimit: 8, maxRotation: 0 } },
                y: { grid: { color: CHART_COLORS.gridLine }, ticks: { callback: v => v + '%' } },
            },
        },
    });
}

/**
 * ML prediction chart
 */
function buildPredictionChart(canvasId, pred) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || !pred || !pred.future_dates) return;

    const histColor = 'rgba(56,189,248,0.8)';
    const predColor = pred.trend === 'UP' ? 'rgba(74,222,128,0.85)' : 'rgba(244,63,94,0.85)';
    const predFill  = pred.trend === 'UP' ? 'rgba(74,222,128,0.07)' : 'rgba(244,63,94,0.07)';

    const allDates  = [...(pred.hist_dates || []), ...(pred.future_dates || [])];
    const histData  = [...(pred.hist_prices || []), ...new Array((pred.future_dates || []).length).fill(null)];
    const predData  = [...new Array((pred.hist_dates || []).length - 1).fill(null),
                       (pred.hist_prices || []).slice(-1)[0],
                       ...(pred.future_prices || [])];

    new Chart(ctx, {
        type: 'line',
        data: {
            labels: allDates,
            datasets: [
                {
                    label: 'Historical',
                    data: histData,
                    borderColor: histColor,
                    backgroundColor: 'rgba(56,189,248,0.06)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.3,
                    pointRadius: 0,
                },
                {
                    label: 'Predicted (7d)',
                    data: predData,
                    borderColor: predColor,
                    backgroundColor: predFill,
                    borderWidth: 2.5,
                    borderDash: [6, 3],
                    fill: true,
                    tension: 0.4,
                    pointRadius: 4,
                    pointBackgroundColor: predColor,
                },
            ],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: { position: 'top', labels: { boxWidth: 12, padding: 16 } },
                tooltip: {
                    backgroundColor: 'rgba(10,22,40,0.92)',
                    borderColor: 'rgba(56,189,248,0.25)',
                    borderWidth: 1,
                    callbacks: { label: ctx => ` ${ctx.dataset.label}: ${ctx.parsed.y?.toFixed(2)}` },
                },
            },
            scales: {
                x: { grid: { color: CHART_COLORS.gridLine }, ticks: { maxTicksLimit: 10, maxRotation: 0 } },
                y: { grid: { color: CHART_COLORS.gridLine }, position: 'right' },
            },
        },
    });
}

/**
 * Portfolio donut chart
 */
function buildPortfolioDonut(canvasId, labels, values) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || !labels.length) return;

    const colors = ['#38bdf8','#4ade80','#f43f5e','#818cf8','#fbbf24','#06b6d4','#a78bfa','#fb7185'];

    new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels,
            datasets: [{
                data: values,
                backgroundColor: colors.slice(0, labels.length),
                borderColor: 'rgba(0,0,0,0.2)',
                borderWidth: 2,
                hoverOffset: 8,
            }],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            cutout: '70%',
            plugins: {
                legend: { position: 'right', labels: { boxWidth: 12, padding: 12 } },
                tooltip: {
                    backgroundColor: 'rgba(10,22,40,0.92)',
                    borderColor: 'rgba(56,189,248,0.25)',
                    borderWidth: 1,
                    callbacks: {
                        label: ctx => ` ${ctx.label}: ₹${ctx.parsed.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`,
                    },
                },
            },
        },
    });
}

// ── BUY MODAL PREFILL ──────────────────────────────────────────
function prefillBuy(symbol, price) {
    const s = document.getElementById('buySymbol');
    const p = document.getElementById('buyPrice');
    if (s) s.value = symbol;
    if (p) p.value = price;
    const modal = document.getElementById('buyModal');
    if (modal) bootstrap.Modal.getOrCreateInstance(modal).show();
}

function prefillSell(symbol, price) {
    const s = document.getElementById('sellSymbol');
    const p = document.getElementById('sellPrice');
    if (s) s.value = symbol;
    if (p) p.value = price;
    const modal = document.getElementById('sellModal');
    if (modal) bootstrap.Modal.getOrCreateInstance(modal).show();
}

// ── CHART PERIOD BUTTONS ──────────────────────────────────────
function initPeriodBtns() {
    document.querySelectorAll('.chart-period-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const period = btn.dataset.period;
            const symbol = btn.dataset.symbol;
            if (!period || !symbol) return;

            document.querySelectorAll('.chart-period-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');

            fetch(`/api/chart-data/${symbol}?period=${period}`)
                .then(r => r.json())
                .then(data => {
                    buildMainChart('mainPriceChart', data, period);
                })
                .catch(console.error);
        });
    });
}

document.addEventListener('DOMContentLoaded', initPeriodBtns);

// ── NUMBER FORMATTING ─────────────────────────────────────────
function fmtNum(n, decimals = 2) {
    if (n == null) return '—';
    return Number(n).toLocaleString('en-IN', { maximumFractionDigits: decimals });
}

// ── TICKER TAPE AUTO-FETCH ────────────────────────────────────
async function loadTickerTape() {
    const tape = document.getElementById('tickerInner');
    if (!tape) return;
    try {
        const resp = await fetch('/api/market-overview');
        const data = await resp.json();
        if (!data.length) return;
        // Duplicate for seamless loop
        const html = [...data, ...data].map(s => {
            const up = s.change_pct >= 0;
            return `<div class="ticker-item">
                <span class="sym">${s.symbol}</span>
                <span class="pr">${s.price.toFixed(2)}</span>
                <span class="${up ? 'up' : 'dn'}">${up ? '+' : ''}${s.change_pct.toFixed(2)}%</span>
            </div>`;
        }).join('');
        tape.innerHTML = html;
    } catch {}
}

document.addEventListener('DOMContentLoaded', loadTickerTape);

// ── CHART API ROUTE (add to window for templates) ─────────────
window.buildMainChart    = buildMainChart;
window.buildVolumeChart  = buildVolumeChart;
window.buildRSIChart     = buildRSIChart;
window.buildMACDChart    = buildMACDChart;
window.buildCompareChart = buildCompareChart;
window.buildPredictionChart = buildPredictionChart;
window.buildPortfolioDonut  = buildPortfolioDonut;
window.prefillBuy        = prefillBuy;
window.prefillSell       = prefillSell;
window.fmtNum            = fmtNum;
