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
  if (!insights || !insights.summary) {
    insightsPanel.innerHTML = '';
    return;
  }

  const summaryCards = insights.summary.map((item) => `<div class="insight-card">${item}</div>`).join('');
  const risksCards = insights.metrics.potential_risks.map((item) => `<div class="insight-card">${item}</div>`).join('');
  insightsPanel.innerHTML = `
    <div class="mb-3">
      <h5 class="h6">Business insights</h5>
      ${summaryCards}
    </div>
    <div>
      <h5 class="h6">Potential risks</h5>
      ${risksCards}
    </div>
  `;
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
  const formData = new FormData(uploadForm);
  setButtonLoading(uploadButton, true, 'Analyzing...');
  uploadFeedback.innerHTML = '<div class="text-muted">Uploading and preparing insights...</div>';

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
    renderPreview(data.preview);
    renderInsights(data.insights);
    uploadFeedback.innerHTML = '<div class="text-success">Dataset ready. You can now ask questions.</div>';
    showToast('Dataset uploaded successfully.', 'success');
  } catch (error) {
    uploadFeedback.innerHTML = `<div class="text-danger">${error.message}</div>`;
    showToast(error.message, 'error');
  } finally {
    setButtonLoading(uploadButton, false, 'Analyze dataset');
  }
});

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
      body: JSON.stringify({ message }),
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
