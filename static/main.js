// Global State
const API_BASE = "."; // Static path relative to website root
let downloadedStocks = [];
let currentStockData = [];
let currentSymbol = null;
let currentPeriod = "all";
let currentChartType = "candle"; // "candle" or "line"
let chartInstance = null; // Store TV chart instance here
let searchDebounceTimeout = null;
let allTickersCache = null; // Store screener tickers in memory for client-side search

// DOM Elements
const tickerSearch = document.getElementById("ticker-search");
const clearSearchBtn = document.getElementById("clear-search-btn");
const suggestionsBox = document.getElementById("suggestions-box");
const suggestionsList = document.getElementById("suggestions-list");
const downloadedList = document.getElementById("downloaded-list");
const downloadedCount = document.getElementById("downloaded-count");
const emptyState = document.getElementById("empty-state");
const dashboardState = document.getElementById("dashboard-state");
const refreshScreenerBtn = document.getElementById("refresh-screener-btn");

// Stock Info Elements
const stockSymbolBadge = document.getElementById("stock-symbol-badge");
const stockNameTitle = document.getElementById("stock-name-title");
const stockLastSync = document.getElementById("stock-last-sync");
const downloadCsvBtn = document.getElementById("download-csv-btn");
const syncStockBtn = document.getElementById("sync-stock-btn");

// Stat Elements
const statDateRange = document.getElementById("stat-date-range");
const statRecordsCount = document.getElementById("stat-records-count");
const statHighPrice = document.getElementById("stat-high-price");
const statAvgVolume = document.getElementById("stat-avg-volume");

// Table & Loading Elements
const tableBody = document.getElementById("table-body");
const loadingModal = document.getElementById("loading-modal");
const loadingTitle = document.getElementById("loading-title");
const loadingDesc = document.getElementById("loading-desc");

// Initial Setup
document.addEventListener("DOMContentLoaded", () => {
    // Load local stock list
    fetchDownloadedList();
    
    // Lucide icons initialization
    if (window.lucide) {
        lucide.createIcons();
    }
    
    // Event Listeners
    tickerSearch.addEventListener("input", handleSearchInput);
    clearSearchBtn.addEventListener("click", clearSearch);
    
    // Close suggestions box when clicking outside
    document.addEventListener("click", (e) => {
        if (!e.target.closest(".sidebar-section")) {
            hideSuggestions();
        }
    });
    
    // Quick load suggestions
    document.querySelectorAll(".chip-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            selectStockOrTriggerDownload(btn.dataset.symbol);
        });
    });
    
    // Chart type controls (Candle vs Line)
    document.querySelectorAll(".chart-type-btn").forEach(btn => {
        btn.addEventListener("click", (e) => {
            document.querySelectorAll(".chart-type-btn").forEach(b => b.classList.remove("active"));
            e.target.classList.add("active");
            currentChartType = e.target.dataset.type;
            renderChart(currentStockData);
        });
    });
    
    // Chart period filters
    document.querySelectorAll(".chart-period-btn").forEach(btn => {
        btn.addEventListener("click", (e) => {
            document.querySelectorAll(".chart-period-btn").forEach(b => b.classList.remove("active"));
            e.target.classList.add("active");
            currentPeriod = e.target.dataset.period;
            renderChart(currentStockData);
        });
    });
    
    // Sync buttons
    syncStockBtn.addEventListener("click", () => {
        if (currentSymbol) {
            triggerStockDownload(currentSymbol, true);
        }
    });
    
    refreshScreenerBtn.addEventListener("click", () => {
        refreshScreenerCache();
    });
});

// Toast Notification Helper
function showToast(message, type = "success") {
    const container = document.getElementById("toast-container");
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    
    let iconName = "check-circle";
    if (type === "error") iconName = "alert-circle";
    if (type === "info") iconName = "info";
    
    toast.innerHTML = `
        <i data-lucide="${iconName}" class="toast-icon"></i>
        <div class="toast-msg">${message}</div>
    `;
    
    container.appendChild(toast);
    if (window.lucide) {
        lucide.createIcons({ attrs: { class: 'toast-icon' } });
    }
    
    // Remove toast after 4s
    setTimeout(() => {
        toast.style.animation = "slideIn 0.3s reverse ease forwards";
        setTimeout(() => {
            toast.remove();
        }, 300);
    }, 4000);
}

// Show/Hide Loading Modal
function showLoading(title, desc) {
    loadingTitle.textContent = title;
    loadingDesc.textContent = desc;
    loadingModal.classList.add("active");
}

function hideLoading() {
    loadingModal.classList.remove("active");
}

// Fetch lists of local datasets
async function fetchDownloadedList() {
    try {
        const response = await fetch(`${API_BASE}/data/downloaded.json`);
        if (response.ok) {
            downloadedStocks = await response.json();
            renderDownloadedList();
            
            // Auto-load the first stock in the list if none is selected yet
            if (downloadedStocks.length > 0 && !currentSymbol) {
                loadStockDashboard(downloadedStocks[0].symbol);
            }
        }
    } catch (error) {
        console.error("Error fetching downloaded list:", error);
        showToast("Failed to load static stock list.", "error");
    }
}

// Render local datasets list in Sidebar
function renderDownloadedList() {
    downloadedCount.textContent = downloadedStocks.length;
    
    if (downloadedStocks.length === 0) {
        downloadedList.innerHTML = `<li class="empty-list-msg">No local stock data yet.</li>`;
        return;
    }
    
    downloadedList.innerHTML = "";
    downloadedStocks.forEach(stock => {
        const li = document.createElement("li");
        li.className = `downloaded-item ${currentSymbol === stock.symbol ? 'active' : ''}`;
        li.innerHTML = `
            <div class="ticker-info">
                <span class="ticker-symbol">${stock.symbol}</span>
                <span class="ticker-name">${stock.name || 'Common Stock'}</span>
            </div>
            <div class="meta-info">
                <span class="count-badge">${stock.record_count.toLocaleString()} rows</span>
                <span class="sync-time">${formatDateString(stock.last_downloaded)}</span>
            </div>
        `;
        li.addEventListener("click", () => {
            loadStockDashboard(stock.symbol);
        });
        downloadedList.appendChild(li);
    });
}

function formatDateString(dateStr) {
    if (!dateStr) return "";
    // e.g. "2026-06-30 00:15:30"
    try {
        const parts = dateStr.split(" ");
        return parts[0];
    } catch(e) {
        return dateStr;
    }
}

// Handle Search Input with Debouncing
function handleSearchInput(e) {
    const val = e.target.value.trim();
    
    if (val.length > 0) {
        clearSearchBtn.style.display = "flex";
    } else {
        clearSearchBtn.style.display = "none";
        hideSuggestions();
        return;
    }
    
    clearTimeout(searchDebounceTimeout);
    searchDebounceTimeout = setTimeout(() => {
        searchTickers(val);
    }, 250);
}

function clearSearch() {
    tickerSearch.value = "";
    clearSearchBtn.style.display = "none";
    hideSuggestions();
}

function hideSuggestions() {
    suggestionsBox.style.display = "none";
}

// Fetch search results from screener cache
async function searchTickers(query) {
    try {
        // Load the full cache once if not already loaded
        if (!allTickersCache) {
            const response = await fetch(`${API_BASE}/data/screener_cache.json`);
            if (response.ok) {
                allTickersCache = await response.json();
            } else {
                allTickersCache = [];
            }
        }
        
        const q = query.toUpperCase().trim();
        if (!q) {
            renderSuggestions([]);
            return;
        }
        
        // Filter tickers client-side
        const results = allTickersCache.filter(stock => {
            const symbol = (stock.symbol || "").toUpperCase();
            const name = (stock.name || "").toUpperCase();
            return symbol.includes(q) || name.includes(q);
        });
        
        // Return top 200 matches
        renderSuggestions(results.slice(0, 200));
    } catch (error) {
        console.error("Error searching tickers:", error);
    }
}

// Render search suggestion items in Dropdown
function renderSuggestions(results) {
    if (results.length === 0) {
        suggestionsList.innerHTML = `<li style="padding: 12px 14px; font-size: 0.8rem; color: var(--text-muted); text-align: center;">No stocks found matching query.</li>`;
        suggestionsBox.style.display = "block";
        return;
    }
    
    suggestionsList.innerHTML = "";
    results.forEach(stock => {
        const symbol = stock.symbol.toUpperCase();
        const name = stock.name || "";
        const cap = stock.marketCap || "N/A";
        
        const isDownloaded = downloadedStocks.some(ds => ds.symbol === symbol);
        
        const li = document.createElement("li");
        li.className = "suggestion-item";
        li.innerHTML = `
            <div class="ticker-info">
                <span class="sym">${symbol}</span>
                <span class="name" title="${name}">${name}</span>
            </div>
            <div class="details">
                <span class="cap">Cap: ${cap}</span>
                <span class="action-indicator" style="${isDownloaded ? 'background-color: rgba(16,185,129,0.1); border-color: rgba(16,185,129,0.2); color: var(--accent-green);' : ''}">
                    ${isDownloaded ? 'Open' : 'Download'}
                </span>
            </div>
        `;
        
        li.addEventListener("click", () => {
            selectStockOrTriggerDownload(symbol);
            clearSearch();
        });
        
        suggestionsList.appendChild(li);
    });
    
    suggestionsBox.style.display = "block";
}

// Select stock or fetch it if not currently downloaded
function selectStockOrTriggerDownload(symbol) {
    const isDownloaded = downloadedStocks.some(ds => ds.symbol === symbol);
    
    if (isDownloaded) {
        loadStockDashboard(symbol);
    } else {
        triggerStockDownload(symbol);
    }
}

// REST call to trigger download
async function triggerStockDownload(symbol, isResync = false) {
    symbol = symbol.toUpperCase().trim();
    showToast(`Download unavailable in static demo.`, "info");
    alert(`Static Demo Mode:\n\nTo download dynamic Nasdaq data for "${symbol}", the application requires running the Python FastAPI backend.\n\nIn this static GitHub Pages demo, you can view the pre-downloaded stocks listed in the sidebar (AAPL, AMZN, GOOGL, MSFT, NVDA, TSLA).`);
}

// Load Stock Dashboard & Visualize
async function loadStockDashboard(symbol) {
    currentSymbol = symbol.toUpperCase();
    
    // Highlight in sidebar
    document.querySelectorAll(".downloaded-item").forEach(item => {
        const itemSymbol = item.querySelector(".ticker-symbol").textContent;
        if (itemSymbol === currentSymbol) {
            item.classList.add("active");
        } else {
            item.classList.remove("active");
        }
    });
    
    try {
        const response = await fetch(`${API_BASE}/data/stocks/${currentSymbol}.json`);
        if (!response.ok) {
            showToast(`Could not load static data for ${currentSymbol}`, "error");
            return;
        }
        
        currentStockData = await response.json();
        
        // Find stock metadata
        const metadata = downloadedStocks.find(s => s.symbol === currentSymbol) || {
            symbol: currentSymbol,
            name: `${currentSymbol} Common Stock`,
            last_downloaded: "Just now"
        };
        
        // Update views
        emptyState.style.display = "none";
        dashboardState.style.display = "block";
        
        // Header
        stockSymbolBadge.textContent = metadata.symbol;
        stockNameTitle.textContent = metadata.name;
        stockLastSync.textContent = `Synced: ${metadata.last_downloaded}`;
        
        // Export CSV Link
        downloadCsvBtn.href = `${API_BASE}/data/CSV/${currentSymbol}.csv`;
        
        // Compute Statistics
        computeStats(currentStockData);
        
        // Render Chart
        renderChart(currentStockData);
        
        // Populate Table Preview
        populateTable(currentStockData);
        
    } catch (error) {
        console.error("Error loading stock dashboard:", error);
        showToast(`Error: ${error.message} (See console)`, "error");
        alert(`Dashboard Load Error:\n\nMessage: ${error.message}\n\nStack:\n${error.stack}`);
    }
}

// Compute Statistics Card Values
function computeStats(data) {
    if (data.length === 0) {
        statDateRange.textContent = "N/A";
        statRecordsCount.textContent = "0 days";
        statHighPrice.textContent = "$0.00";
        statAvgVolume.textContent = "0";
        return;
    }
    
    const start = data[0].date;
    const end = data[data.length - 1].date;
    statDateRange.textContent = `${start.substring(0, 4)} - ${end.substring(0, 4)}`;
    statRecordsCount.textContent = `${data.length.toLocaleString()} days`;
    
    let maxHigh = 0;
    let totalVolume = 0;
    
    data.forEach(day => {
        if (day.high > maxHigh) maxHigh = day.high;
        totalVolume += day.volume;
    });
    
    statHighPrice.textContent = `$${maxHigh.toFixed(2)}`;
    
    const avgVol = Math.round(totalVolume / data.length);
    statAvgVolume.textContent = avgVol.toLocaleString();
}

// Populate recent 15 days in table
function populateTable(data) {
    tableBody.innerHTML = "";
    
    // Sort descending by date (newest first) for display
    const sortedData = [...data].reverse();
    const previewData = sortedData.slice(0, 15);
    
    previewData.forEach(day => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${day.date}</td>
            <td>$${day.open.toFixed(2)}</td>
            <td>$${day.high.toFixed(2)}</td>
            <td>$${day.low.toFixed(2)}</td>
            <td class="price-close">$${day.close.toFixed(2)}</td>
            <td class="volume-val">${day.volume.toLocaleString()}</td>
        `;
        tableBody.appendChild(tr);
    });
}

// Render visual chart with TradingView Lightweight Charts
function renderChart(data) {
    if (data.length === 0) return;
    
    // Filter data based on selected period
    let filteredData = [...data];
    const todayStr = data[data.length - 1].date;
    const endDt = new Date(todayStr);
    
    if (currentPeriod === "3m") {
        const startDt = new Date(endDt);
        startDt.setMonth(startDt.getMonth() - 3);
        filteredData = data.filter(d => new Date(d.date) >= startDt);
    } else if (currentPeriod === "1y") {
        const startDt = new Date(endDt);
        startDt.setFullYear(startDt.getFullYear() - 1);
        filteredData = data.filter(d => new Date(d.date) >= startDt);
    } else if (currentPeriod === "5y") {
        const startDt = new Date(endDt);
        startDt.setFullYear(startDt.getFullYear() - 5);
        filteredData = data.filter(d => new Date(d.date) >= startDt);
    }
    
    const container = document.getElementById("chart-container");
    container.innerHTML = ""; // Clean up previous charts
    
    // Create floating legend element
    const legend = document.createElement("div");
    legend.className = "chart-legend";
    container.appendChild(legend);
    
    // Initialize TradingView Lightweight Chart
    const chart = LightweightCharts.createChart(container, {
        width: container.clientWidth,
        height: 380,
        layout: {
            background: { type: 'solid', color: 'transparent' },
            textColor: '#94a3b8',
            fontFamily: 'Inter, sans-serif',
        },
        grid: {
            vertLines: { color: 'rgba(255, 255, 255, 0.02)' },
            horzLines: { color: 'rgba(255, 255, 255, 0.04)' },
        },
        crosshair: {
            mode: LightweightCharts.CrosshairMode.Normal,
            vertLine: {
                color: 'rgba(0, 242, 254, 0.3)',
                width: 1,
                style: 3, // dashed
            },
            horzLine: {
                color: 'rgba(0, 242, 254, 0.3)',
                width: 1,
                style: 3, // dashed
            }
        },
        rightPriceScale: {
            borderColor: 'rgba(255, 255, 255, 0.07)',
            scaleMargins: {
                top: 0.1,
                bottom: 0.25, // Leaves space for volume at bottom
            },
        },
        timeScale: {
            borderColor: 'rgba(255, 255, 255, 0.07)',
        },
    });
    
    chartInstance = chart; // Save instance
    
    let mainSeries = null;
    
    if (currentChartType === "candle") {
        mainSeries = chart.addSeries(LightweightCharts.CandlestickSeries, {
            upColor: '#10b981',
            downColor: '#ef4444',
            borderUpColor: '#10b981',
            borderDownColor: '#ef4444',
            wickUpColor: '#10b981',
            wickDownColor: '#ef4444',
        });
        
        const candleData = filteredData.map(d => ({
            time: d.date,
            open: d.open,
            high: d.high,
            low: d.low,
            close: d.close
        }));
        mainSeries.setData(candleData);
    } else {
        mainSeries = chart.addSeries(LightweightCharts.AreaSeries, {
            lineColor: '#00f2fe',
            topColor: 'rgba(0, 242, 254, 0.22)',
            bottomColor: 'rgba(0, 242, 254, 0.00)',
            lineWidth: 2,
        });
        
        const lineData = filteredData.map(d => ({
            time: d.date,
            value: d.close
        }));
        mainSeries.setData(lineData);
    }
    
    // Add Volume Overlay (Histogram)
    const volumeSeries = chart.addSeries(LightweightCharts.HistogramSeries, {
        color: 'rgba(139, 92, 246, 0.15)',
        priceFormat: {
            type: 'volume',
        },
        priceScaleId: 'volume-scale', // Use dedicated overlay scale
    });
    
    // Position Volume at the bottom 20%
    chart.priceScale('volume-scale').applyOptions({
        scaleMargins: {
            top: 0.8,
            bottom: 0,
        },
        visible: false, // hide vertical scale axis for volume
    });
    
    const volumeData = filteredData.map(d => ({
        time: d.date,
        value: d.volume,
        color: d.close >= d.open ? 'rgba(16, 185, 129, 0.18)' : 'rgba(239, 68, 68, 0.18)'
    }));
    volumeSeries.setData(volumeData);
    
    // Responsiveness resize observer
    const resizeObserver = new ResizeObserver(entries => {
        if (entries.length === 0 || !chart) return;
        const { width } = entries[0].contentRect;
        chart.resize(width, 380);
    });
    resizeObserver.observe(container);
    
    // Update legend values helper
    const updateLegend = (item) => {
        if (!item) return;
        const color = item.close >= item.open ? '#10b981' : '#ef4444';
        legend.innerHTML = `
            <span class="legend-item"><span class="legend-lbl">O:</span> <span class="legend-val">$${item.open.toFixed(2)}</span></span>
            <span class="legend-item"><span class="legend-lbl">H:</span> <span class="legend-val">$${item.high.toFixed(2)}</span></span>
            <span class="legend-item"><span class="legend-lbl">L:</span> <span class="legend-val">$${item.low.toFixed(2)}</span></span>
            <span class="legend-item"><span class="legend-lbl">C:</span> <span class="legend-val" style="color: ${color}">$${item.close.toFixed(2)}</span></span>
            <span class="legend-item"><span class="legend-lbl">V:</span> <span class="legend-val">${item.volume.toLocaleString()}</span></span>
        `;
    };
    
    // Default legend values (last trading day)
    updateLegend(filteredData[filteredData.length - 1]);
    
    // Update legend on crosshair hover
    chart.subscribeCrosshairMove(param => {
        if (param.time) {
            let searchTime = param.time;
            if (typeof searchTime === 'object') {
                searchTime = `${searchTime.year}-${String(searchTime.month).padStart(2, '0')}-${String(searchTime.day).padStart(2, '0')}`;
            }
            const hoverItem = filteredData.find(d => d.date === searchTime);
            if (hoverItem) {
                updateLegend(hoverItem);
            }
        } else {
            // Revert to last record values
            updateLegend(filteredData[filteredData.length - 1]);
        }
    });
}

// Refresh complete Screener Tickers cache
async function refreshScreenerCache() {
    showToast(`Screener refresh unavailable in static demo.`, "info");
    alert(`Static Demo Mode:\n\nUpdating the Nasdaq equity directory screener cache requires running the Python FastAPI backend.`);
}
