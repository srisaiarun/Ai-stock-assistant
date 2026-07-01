const uploadForm = document.getElementById('uploadForm');
const uploadButton = document.getElementById('uploadButton');
const uploadFeedback = document.getElementById('uploadFeedback');
const chatForm = document.getElementById('chatForm');
const chatInput = document.getElementById('chatInput');
const chatButton = document.getElementById('chatButton');
const chatMessages = document.getElementById('chatMessages');
const previewPanel = document.getElementById('previewPanel');
const insightsPanel = document.getElementById('insightsPanel');
const rowCount = document.getElementById('rowCount');
const columnCount = document.getElementById('columnCount');
const fileName = document.getElementById('fileName');
const heroRows = document.getElementById('heroRows');
const heroCols = document.getElementById('heroCols');
const toastContainer = document.getElementById('toastContainer');
const dashboardCards = document.getElementById('dashboardCards');
const downloadExcel = document.getElementById('downloadExcel');
const downloadPDF = document.getElementById('downloadPDF');
const downloadCSV = document.getElementById('downloadCSV');
const downloadMarkdown = document.getElementById('downloadMarkdown');
const categoryChartCanvas = document.getElementById('categoryChart');
const supplierChartCanvas = document.getElementById('supplierChart');
const warehouseChartCanvas = document.getElementById('warehouseChart');
const inventoryChartCanvas = document.getElementById('inventoryChart');
const stockChartCanvas = document.getElementById('stockChart');
let categoryChart;
let supplierChart;
let warehouseChart;
let inventoryChart;
let stockChart;
const PALETTE = ['#4F7CFF', '#FF7F50', '#9B59B6', '#2ECC71', '#F1C40F', '#E67E22', '#1ABC9C', '#34495E'];
const NF = new Intl.NumberFormat();

function showToast(message, type = 'success') {
  const toast = document.createElement('div');
  toast.className = `toast-item ${type}`;
  toast.textContent = message;
  toastContainer.appendChild(toast);
  setTimeout(() => toast.remove(), 3000);
}

function setButtonLoading(button, isLoading, label = 'Send') {
  if (isLoading) {
    button.disabled = true;
    button.innerHTML = `<span class="spinner"></span>`;
  } else {
    button.disabled = false;
    button.innerHTML = label;
  }
}

function resetDashboardState() {
  currentFilters = {};
  currentAnalytics = null;
  if (uploadFeedback) uploadFeedback.innerHTML = '';
  if (fileName) fileName.textContent = 'None';
  if (rowCount) rowCount.textContent = '0';
  if (columnCount) columnCount.textContent = '0';
  if (heroRows) heroRows.textContent = '0';
  if (heroCols) heroCols.textContent = '0';
  if (previewPanel) previewPanel.innerHTML = '<p class="text-muted">Upload a CSV file to see a preview.</p>';
  if (dashboardCards) dashboardCards.innerHTML = '';
  const datasetSummary = document.getElementById('datasetSummary');
  if (datasetSummary) datasetSummary.innerHTML = '';
  const aiPanel = document.getElementById('aiPanel');
  if (aiPanel) aiPanel.innerHTML = '<div class="text-muted">Preparing a fresh dataset...</div>';
  const container = document.getElementById('filtersContainer');
  if (container) container.innerHTML = '';
  if (chatMessages) chatMessages.innerHTML = '';
}

function renderPreview(preview) {
  if (!preview || preview.length === 0) {
    previewPanel.innerHTML = '<p class="text-muted">No preview available.</p>';
    return;
  }

  const headers = Object.keys(preview[0]);
  const rows = preview.map((row) => `<tr>${headers.map((header) => `<td>${row[header] ?? ''}</td>`).join('')}</tr>`).join('');
  previewPanel.innerHTML = `
    <div class="table-responsive">
      <table class="table table-dark table-striped align-middle">
        <thead>
          <tr>${headers.map((header) => `<th>${header}</th>`).join('')}</tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  `;
}

function renderInsights(insights) {
  const target = document.getElementById('datasetSummary') || insightsPanel;
  if (!insights || !insights.summary) {
    if (target) target.innerHTML = '';
    return;
  }

  const s = insights.summary;
  const rows = s.rows ?? 0;
  const cols = s.columns ?? 0;
  const missing = s.missing_values_total ?? 0;
  const duplicates = s.duplicate_rows ?? 0;
  const keys = (s.potential_primary_keys || []).join(', ') || 'None'

  if (target) target.innerHTML = `
    <div class="mb-3">
      <h5 class="h6">Dataset summary</h5>
      <div class="insight-card">Rows: ${rows}</div>
      <div class="insight-card">Columns: ${cols}</div>
      <div class="insight-card">Missing values: ${missing}</div>
      <div class="insight-card">Duplicate rows: ${duplicates}</div>
      <div class="insight-card">Potential keys: ${keys}</div>
    </div>
  `;
}

function renderDashboardCards(analytics) {
  if (!dashboardCards) {
    return;
  }
  const s = analytics.summary || {};
  const firstNumeric = (s.numeric_columns || [])[0];
  const numericStats = analytics.column_stats?.numeric?.[firstNumeric] || {};
  const cards = [
    { label: 'Rows', value: s.rows ?? 0 },
    { label: 'Columns', value: s.columns ?? 0 },
    { label: 'Filtered Rows', value: s.rows ?? 0 },
    { label: 'Average (' + (firstNumeric || '-') + ')', value: numericStats.mean ?? 'N/A' },
    { label: 'Sum (' + (firstNumeric || '-') + ')', value: numericStats.sum ?? 'N/A' },
    { label: 'Median (' + (firstNumeric || '-') + ')', value: numericStats.median ?? 'N/A' },
    { label: 'Min (' + (firstNumeric || '-') + ')', value: numericStats.min ?? 'N/A' },
    { label: 'Max (' + (firstNumeric || '-') + ')', value: numericStats.max ?? 'N/A' },
    { label: 'Missing values', value: s.missing_values_total ?? 0 },
    { label: 'Duplicate rows', value: s.duplicate_rows ?? 0 },
  ];

  dashboardCards.innerHTML = cards
    .map(
      (card) => `
      <div class="col-sm-6 col-xl-4">
        <div class="dashboard-card glass-card p-3">
          <span class="dashboard-label">${card.label}</span>
          <strong class="dashboard-value">${typeof card.value === 'number' ? NF.format(card.value) : card.value}</strong>
        </div>
      </div>`
    )
    .join('');
}

function buildChartData(summary, valueKey = 'products') {
  if (!Array.isArray(summary)) {
    return { labels: [], values: [] };
  }

  const labels = summary.map((item) => item[Object.keys(item)[0]] || 'Unknown');
  const values = summary.map((item) => Number(item[valueKey] || 0));
  return { labels, values };
}

function renderCharts(analytics) {
  const colStats = analytics.column_stats || {};
  const catCols = Object.keys(colStats.categorical || {});
  const numCols = Object.keys(colStats.numeric || {});
  // Pick up to three categorical and numeric columns to visualize.
  const pickCat = (i) => catCols[i] || null;
  const pickNum = (i) => numCols[i] || null;

  const makeCatData = (col) => {
    if (!col) return { labels: [], values: [] };
    const top = colStats.categorical[col].top_values || {};
    const labels = Object.keys(top);
    const values = Object.values(top).map(v => Number(v));
    return { labels, values };
  };

  const makeNumHist = (col) => {
    if (!col) return { labels: [], values: [] };
    const hist = colStats.numeric[col].histogram || {};
    const labels = Object.keys(hist);
    const values = Object.values(hist).map(v => Number(v));
    return { labels, values };
  };

  const categoryData = makeCatData(pickCat(0));
  const supplierData = makeCatData(pickCat(1));
  const warehouseData = makeCatData(pickCat(2));
  const numericData = makeNumHist(pickNum(0));

  const createChart = (canvas, labels, data, label, type = 'bar', meta = {}) => {
    if (!canvas) return null;

    const chartLabels = Array.isArray(labels) ? labels : [];
    const chartData = Array.isArray(data) ? data : [];

    // build colors: categorical charts use per-bar colors, numeric histograms use single color
    let backgroundColor;
    if (chartLabels.length > 1) {
      backgroundColor = chartLabels.map((_, i) => PALETTE[i % PALETTE.length] + 'cc');
    } else {
      backgroundColor = PALETTE[0] + 'bf';
    }

    const c = new Chart(canvas, {
      type,
      data: {
        labels: chartLabels,
        datasets: [{
          label: label || '',
          data: chartData,
          backgroundColor,
          borderColor: PALETTE[0],
          borderWidth: 1,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          title: {
            display: !!label,
            text: label || '',
            font: { weight: '600' },
          },
          legend: { display: true, position: 'bottom' },
          subtitle: { display: !!meta.subtitle, text: meta.subtitle || '' },
          tooltip: {
            callbacks: {
              label: function(context) {
                const v = context.parsed.y ?? context.parsed ?? 0;
                return `${context.dataset.label ? context.dataset.label + ': ' : ''}${NF.format(v)}`;
              }
            }
          }
        },
        scales: {
          x: {
            ticks: { maxRotation: 45, autoSkip: true, maxTicksLimit: 12 },
          },
          y: {
            beginAtZero: true,
            ticks: {
              callback: function(value) { return NF.format(value); }
            }
          }
        }
      }
    });

    // expose for toolbar actions and enhance interactions
    try { window[canvas.id] = c; } catch (e) {}
    enhanceChartInteractions(c, meta);
    return c;
  };

  if (categoryChart) categoryChart.destroy();
  if (supplierChart) supplierChart.destroy();
  if (warehouseChart) warehouseChart.destroy();
  if (inventoryChart) inventoryChart.destroy();
  if (stockChart) stockChart.destroy();

  categoryChart = createChart(categoryChartCanvas, categoryData.labels, categoryData.values, catCols[0] ? `${catCols[0]} distribution` : '', 'bar', { col: pickCat(0) });
  supplierChart = createChart(supplierChartCanvas, supplierData.labels, supplierData.values, pickCat(1) ? `${pickCat(1)} distribution` : '', 'bar', { col: pickCat(1) });
  warehouseChart = createChart(warehouseChartCanvas, warehouseData.labels, warehouseData.values, pickCat(2) ? `${pickCat(2)} distribution` : '', 'bar', { col: pickCat(2) });
  inventoryChart = createChart(inventoryChartCanvas, numericData.labels, numericData.values, pickNum(0) ? `${pickNum(0)} histogram` : '', 'bar', { col: pickNum(0) });
  stockChart = createChart(stockChartCanvas, categoryData.labels, categoryData.values, catCols[0] ? `${catCols[0]} top values` : '', 'bar', { col: pickCat(0) });
}

// Application state
let currentAnalytics = null;
let currentFilters = {}; // { column: { values: [...] } }
let uploadedFilename = '';

function populateFilters(analytics) {
  const container = document.getElementById('filtersContainer');
  container.innerHTML = '';
  if (!analytics || !analytics.column_stats) return;
  const cat = Object.keys(analytics.column_stats.categorical || {});

  cat.forEach((col) => {
    const top = analytics.column_stats.categorical[col].top_values || {};
    const group = document.createElement('div');
    group.className = 'filters-group';
    group.innerHTML = `
      <div class="filter-label">${col}</div>
      <input class="filter-search" placeholder="Search values..." data-col="${col}" />
      <div class="filter-values" data-col="${col}"></div>
    `;

    container.appendChild(group);

    const valuesContainer = group.querySelector('.filter-values');
    Object.keys(top).slice(0, 200).forEach((val) => {
      const id = `chk_${col}_${btoa(val).replace(/=/g,'')}`;
      const el = document.createElement('div');
      el.innerHTML = `<label class="d-flex align-items-center"><input type="checkbox" data-col="${col}" data-val="${val}" /> <span class="ms-2">${val} <small class="text-muted">(${top[val]})</small></span></label>`;
      valuesContainer.appendChild(el);
    });

    const search = group.querySelector('.filter-search');
    search.addEventListener('input', (e) => {
      const q = e.target.value.toLowerCase();
      Array.from(valuesContainer.querySelectorAll('label')).forEach((lbl) => {
        lbl.style.display = lbl.textContent.toLowerCase().includes(q) ? '' : 'none';
      });
    });
  });
}

function collectFilters() {
  const container = document.getElementById('filtersContainer');
  const checks = container.querySelectorAll('input[type="checkbox"]');
  const filters = {};
  checks.forEach((cb) => {
    if (cb.checked) {
      const col = cb.dataset.col;
      const val = cb.dataset.val;
      if (!filters[col]) filters[col] = { values: [] };
      filters[col].values.push(val);
    }
  });
  return filters;
}

async function applyFilters() {
  const filters = collectFilters();
  currentFilters = filters;
  // show loading
  document.getElementById('aiPanel').innerHTML = '<div class="skeleton" style="height:120px"></div>';

  try {
    const resp = await fetch('/api/filtered_analytics', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filters }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || 'Failed to get filtered analytics');

    currentAnalytics = data.analytics;
    // update UI
    rowCount.textContent = data.rows;
    heroRows.textContent = data.rows;
    columnCount.textContent = data.columns;
    renderPreview(currentAnalytics.summary.sample_rows || []);
    renderInsights(currentAnalytics);
    renderDashboardCards(currentAnalytics);
    renderCharts(currentAnalytics);

    // Ask AI for updated insights using chat endpoint (uses filtered data)
    const aiResp = await fetch('/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: 'Please provide a concise business summary and recommendations for this dataset.', filters }),
    });
    const aiData = await aiResp.json();
    if (aiResp.ok && aiData.answer) {
      document.getElementById('aiPanel').innerHTML = aiData.answer;
    } else {
      document.getElementById('aiPanel').innerHTML = '<div class="text-muted">No insights available.</div>';
    }

  } catch (err) {
    showToast(err.message, 'error');
    document.getElementById('aiPanel').innerHTML = '<div class="text-danger">Error loading insights.</div>';
  }
}

function clearFilters() {
  const container = document.getElementById('filtersContainer');
  if (!container) return;
  container.querySelectorAll('input[type="checkbox"]').forEach(cb => cb.checked = false);
  currentFilters = {};
}

// Chart interactions: clicking a bar applies that value as a filter for the chart's column
function enhanceChartInteractions(chart, meta) {
  if (!chart || !meta || !meta.col) return;
  chart.options.onClick = function(evt, elements) {
    if (!elements || elements.length === 0) return;
    const idx = elements[0].index;
    const label = this.data.labels[idx];
    // set the checkbox for this column value
    const container = document.getElementById('filtersContainer');
    const chk = container.querySelector(`input[type=checkbox][data-col='${meta.col}'][data-val='${label}']`);
    if (chk) {
      // toggle selection
      chk.checked = !chk.checked;
      // apply filters immediately to enable cross-filtering
      applyFilters();
    }
  };
}

// Toolbar actions: download, reset zoom, fullscreen
function attachToolbarActions() {
  document.querySelectorAll('.chart-download').forEach(btn => {
    btn.addEventListener('click', (e) => {
      const target = e.currentTarget.dataset.target;
      const canvas = document.getElementById(target);
      if (!canvas) return;
      const url = canvas.toDataURL('image/png');
      const a = document.createElement('a');
      a.href = url;
      a.download = `${target}.png`;
      a.click();
    });
  });

  document.querySelectorAll('.chart-zoom-reset').forEach(btn => {
    btn.addEventListener('click', (e) => {
      const target = e.currentTarget.dataset.target;
      const chart = window[target];
      if (chart && chart.resetZoom) chart.resetZoom();
    });
  });

  document.querySelectorAll('.chart-fullscreen').forEach(btn => {
    btn.addEventListener('click', (e) => {
      const target = e.currentTarget.dataset.target;
      const canvas = document.getElementById(target);
      if (!canvas) return;
      const el = canvas.closest('.chart-card') || canvas.parentElement;
      if (document.fullscreenElement) document.exitFullscreen();
      else el.requestFullscreen();
    });
  });
}

// wire apply/clear buttons
document.getElementById('applyFiltersBtn')?.addEventListener('click', (e) => { applyFilters(); });
document.getElementById('clearFiltersBtn')?.addEventListener('click', (e) => { clearFilters(); applyFilters(); });

// attach toolbar at load
document.addEventListener('DOMContentLoaded', () => { attachToolbarActions(); });

function downloadFile(path) {
  const a = document.createElement('a');
  a.href = path;
  a.setAttribute('download', '');
  document.body.appendChild(a);
  a.click();
  a.remove();
}

function appendMessage(role, content) {
  const wrapper = document.createElement('div');
  wrapper.className = `message ${role === 'user' ? 'message-user' : 'message-assistant'}`;
  const bubble = document.createElement('div');
  bubble.className = 'message-bubble';
  bubble.innerHTML = role === 'assistant' ? marked.parse(content) : content;
  wrapper.appendChild(bubble);
  chatMessages.appendChild(wrapper);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

uploadForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  resetDashboardState();
  uploadedFilename = '';
  const formData = new FormData(uploadForm);
  setButtonLoading(uploadButton, true, 'Analyzing...');
  if (uploadFeedback) {
    uploadFeedback.innerHTML = '<div class="text-muted">Uploading and preparing insights...</div>';
  }

  try {
    const response = await fetch('/upload', {
      method: 'POST',
      body: formData,
    });
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || 'Upload failed.');
    }

    rowCount.textContent = data.rows;
    columnCount.textContent = data.columns;
    fileName.textContent = data.filename;
    heroRows.textContent = data.rows;
    heroCols.textContent = data.columns;
    uploadedFilename = data.filename;
    renderPreview(data.preview);
    currentAnalytics = data.analytics;
    populateFilters(data.analytics);
    renderInsights(data.analytics);
    renderDashboardCards(data.analytics);
    renderCharts(data.analytics);
    attachToolbarActions();
    const aiPanelEl = document.getElementById('aiPanel');
    if (aiPanelEl) {
      aiPanelEl.innerHTML = '<div class="text-muted">Refreshing AI insights for the uploaded dataset...</div>';
    }
    await applyFilters();
    if (uploadFeedback) {
      uploadFeedback.innerHTML = '<div class="text-success">Dataset ready. You can now ask questions.</div>';
    }
    showToast('Dataset uploaded successfully.', 'success');
  } catch (error) {
    if (uploadFeedback) {
      uploadFeedback.innerHTML = `<div class="text-danger">${error.message}</div>`;
    }
    showToast(error.message, 'error');
  } finally {
    setButtonLoading(uploadButton, false, 'Analyze dataset');
  }
});

downloadExcel?.addEventListener('click', () => downloadFile('/export/excel'));
downloadPDF?.addEventListener('click', () => downloadFile('/export/pdf'));
downloadCSV?.addEventListener('click', () => downloadFile('/export/csv'));
downloadMarkdown?.addEventListener('click', () => downloadFile('/export/markdown'));

chatForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const message = chatInput.value.trim();
  if (!message) {
    return;
  }

  appendMessage('user', message);
  chatInput.value = '';
  setButtonLoading(chatButton, true, 'Sending');

  const typingIndicator = document.createElement('div');
  typingIndicator.className = 'message message-assistant';
  typingIndicator.innerHTML = '<div class="message-bubble"><span class="spinner"></span> Thinking...</div>';
  chatMessages.appendChild(typingIndicator);
  chatMessages.scrollTop = chatMessages.scrollHeight;

  try {
    const response = await fetch('/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, filters: currentFilters }),
    });
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || 'Chat request failed.');
    }

    typingIndicator.remove();
    appendMessage('assistant', data.answer);
    showToast('Assistant responded.', 'success');
  } catch (error) {
    typingIndicator.remove();
    appendMessage('assistant', `Error: ${error.message}`);
    showToast(error.message, 'error');
  } finally {
    setButtonLoading(chatButton, false, 'Send');
    chatInput.focus();
  }
});

chatInput.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault();
    chatForm.requestSubmit();
  }
});
