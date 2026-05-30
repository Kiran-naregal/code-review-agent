/**
 * CodeReview Frontend — app.js
 *
 * Handles:
 *   - Tab switching (snippet / file / github)
 *   - File drag-and-drop + browse
 *   - Line numbers in the code editor
 *   - API calls to the FastAPI backend
 *   - Rendering findings + report
 *   - Copy / download report
 *   - Toast notifications
 */

const API_BASE = 'http://localhost:8000';

// ── Element refs ──────────────────────────────────────────

const tabs          = document.querySelectorAll('.tab');
const tabContents   = document.querySelectorAll('.tab-content');

const codeInput     = document.getElementById('code-input');
const lineNumbers   = document.getElementById('line-numbers');
const languageSel   = document.getElementById('language-select');

const fileInput     = document.getElementById('file-input');
const dropzone      = document.getElementById('dropzone');
const dropzoneInner = document.querySelector('.dropzone-inner');
const dropzoneSel   = document.getElementById('dropzone-selected');
const selectedName  = document.getElementById('selected-filename');
const clearFileBtn  = document.getElementById('clear-file');

const githubInput   = document.getElementById('github-input');

const reviewBtn     = document.getElementById('review-btn');
const clearBtn      = document.getElementById('clear-btn');

const resultsIdle   = document.getElementById('results-idle');
const resultsLoad   = document.getElementById('results-loading');
const resultsOut    = document.getElementById('results-output');

const agentLogic    = document.getElementById('agent-logic');
const agentSec      = document.getElementById('agent-security');
const agentStyle    = document.getElementById('agent-style');
const agentSuper    = document.getElementById('agent-supervisor');
const loadStatus    = document.getElementById('loading-status');

const resultsMeta   = document.getElementById('results-meta');
const findingsSumm  = document.getElementById('findings-summary');
const findingsList  = document.getElementById('findings-list');
const reportBody    = document.getElementById('report-body');
const errorSection  = document.getElementById('error-section');
const errorList     = document.getElementById('error-list');

const copyBtn       = document.getElementById('copy-btn');
const downloadBtn   = document.getElementById('download-btn');

// ── State ─────────────────────────────────────────────────

let activeTab = 'snippet';
let selectedFile = null;
let lastReport = '';

// ── Tabs ──────────────────────────────────────────────────

tabs.forEach(tab => {
  tab.addEventListener('click', () => {
    const target = tab.dataset.tab;
    activeTab = target;

    tabs.forEach(t => {
      t.classList.toggle('active', t.dataset.tab === target);
      t.setAttribute('aria-selected', t.dataset.tab === target);
    });

    tabContents.forEach(tc => {
      tc.classList.toggle('active', tc.id === `tab-${target}`);
    });
  });
});

// ── Line numbers ──────────────────────────────────────────

function updateLineNumbers() {
  const lines = codeInput.value.split('\n').length;
  lineNumbers.textContent = Array.from({ length: lines }, (_, i) => i + 1).join('\n');
}

codeInput.addEventListener('input', updateLineNumbers);
codeInput.addEventListener('keydown', e => {
  // Tab key inserts spaces instead of changing focus
  if (e.key === 'Tab') {
    e.preventDefault();
    const start = codeInput.selectionStart;
    const end   = codeInput.selectionEnd;
    codeInput.value = codeInput.value.slice(0, start) + '  ' + codeInput.value.slice(end);
    codeInput.selectionStart = codeInput.selectionEnd = start + 2;
    updateLineNumbers();
  }
});

// Sync scroll of line numbers with editor
codeInput.addEventListener('scroll', () => {
  lineNumbers.scrollTop = codeInput.scrollTop;
});

// ── File upload ───────────────────────────────────────────

function setSelectedFile(file) {
  if (!file) return;
  selectedFile = file;
  selectedName.textContent = file.name;
  dropzoneInner.hidden = true;
  dropzoneSel.hidden = false;
}

function clearFile() {
  selectedFile = null;
  fileInput.value = '';
  dropzoneSel.hidden = true;
  dropzoneInner.hidden = false;
}

fileInput.addEventListener('change', e => {
  if (e.target.files[0]) setSelectedFile(e.target.files[0]);
});

clearFileBtn.addEventListener('click', e => {
  e.stopPropagation();
  e.preventDefault();
  clearFile();
});

// Drag and drop
dropzone.addEventListener('dragover', e => {
  e.preventDefault();
  dropzone.classList.add('drag-over');
});

['dragleave', 'dragend'].forEach(ev =>
  dropzone.addEventListener(ev, () => dropzone.classList.remove('drag-over'))
);

dropzone.addEventListener('drop', e => {
  e.preventDefault();
  dropzone.classList.remove('drag-over');
  const file = e.dataTransfer.files[0];
  if (file) setSelectedFile(file);
});

dropzone.addEventListener('keydown', e => {
  if (e.key === 'Enter' || e.key === ' ') fileInput.click();
});

// ── Pipeline animation ────────────────────────────────────

const AGENTS = [
  { el: agentLogic,  label: 'Running logic agent…' },
  { el: agentSec,    label: 'Running security agent…' },
  { el: agentStyle,  label: 'Running style agent…' },
  { el: agentSuper,  label: 'Synthesising report…' },
];

let pipelineTimer = null;

function startPipelineAnimation() {
  AGENTS.forEach(a => {
    a.el.classList.remove('active', 'done');
  });
  loadStatus.textContent = 'Initialising agents…';

  let step = 0;
  const advance = () => {
    if (step > 0) {
      AGENTS[step - 1].el.classList.remove('active');
      AGENTS[step - 1].el.classList.add('done');
    }
    if (step < AGENTS.length) {
      AGENTS[step].el.classList.add('active');
      loadStatus.textContent = AGENTS[step].label;
      step++;
      // Rough timing: each agent ~3s, supervisor ~2s
      const delay = step < AGENTS.length ? 3000 : 2000;
      pipelineTimer = setTimeout(advance, delay);
    }
  };
  advance();
}

function stopPipelineAnimation() {
  clearTimeout(pipelineTimer);
  AGENTS.forEach(a => {
    a.el.classList.remove('active');
    a.el.classList.add('done');
  });
}

// ── UI state helpers ──────────────────────────────────────

function showIdle() {
  resultsIdle.hidden = false;
  resultsLoad.hidden = true;
  resultsOut.hidden  = true;
}

function showLoading() {
  resultsIdle.hidden = true;
  resultsLoad.hidden = false;
  resultsOut.hidden  = true;
  startPipelineAnimation();
}

function showOutput() {
  stopPipelineAnimation();
  resultsIdle.hidden = true;
  resultsLoad.hidden = true;
  resultsOut.hidden  = false;
}

// ── Severity helpers ──────────────────────────────────────

function severityClass(s) {
  const map = { high: 'high', medium: 'medium', low: 'low', info: 'info' };
  return map[(s || '').toLowerCase()] || 'info';
}

function countBySeverity(findings) {
  const counts = { high: 0, medium: 0, low: 0, info: 0 };
  findings.forEach(f => {
    const k = (f.severity || '').toLowerCase();
    if (k in counts) counts[k]++;
    else counts.info++;
  });
  return counts;
}

// ── Render results ────────────────────────────────────────

function renderResults(data) {
  // Meta bar
  const metaParts = [];
  if (data.language) metaParts.push({ key: 'lang',     val: data.language });
  if (data.filename) metaParts.push({ key: 'file',     val: data.filename });
  metaParts.push({ key: 'findings', val: data.findings.length });

  resultsMeta.innerHTML = metaParts
    .map(m => `<div class="meta-item">
      <span class="meta-key">${m.key}</span>
      <span class="meta-val">${m.val}</span>
    </div>`)
    .join('');

  // Severity summary
  const counts = countBySeverity(data.findings);
  const badgeOrder = ['high', 'medium', 'low', 'info'];
  findingsSumm.innerHTML = badgeOrder
    .filter(s => counts[s] > 0)
    .map(s => `<div class="sev-badge ${s}">
      <span class="sev-badge-count">${counts[s]}</span> ${s}
    </div>`)
    .join('');

  if (data.findings.length === 0) {
    findingsSumm.innerHTML = '<div class="sev-badge info"><span class="sev-badge-count">0</span> findings</div>';
  }

  // Findings cards
  findingsList.innerHTML = '';
  data.findings.forEach((f, i) => {
    const sc   = severityClass(f.severity);
    const hint = f.line_hint ? `<span class="finding-hint">${f.line_hint}</span>` : '';
    const card = document.createElement('div');
    card.className = `finding-card ${sc}`;
    card.style.animationDelay = `${i * 40}ms`;
    card.innerHTML = `
      <div class="finding-top">
        <span class="finding-agent ${f.agent}">${f.agent}</span>
        <span class="finding-title">${escHtml(f.title)}</span>
        ${hint}
      </div>
      <div class="finding-desc">${escHtml(f.description)}</div>
    `;
    findingsList.appendChild(card);
  });

  // Report
  lastReport = data.report;
  reportBody.textContent = data.report;

  // Errors
  if (data.errors && data.errors.length > 0) {
    errorSection.hidden = false;
    errorList.innerHTML = data.errors
      .map(e => `<li>${escHtml(e)}</li>`)
      .join('');
  } else {
    errorSection.hidden = true;
    errorList.innerHTML = '';
  }

  showOutput();
}

function escHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// ── API call ──────────────────────────────────────────────

async function runReview() {
  reviewBtn.disabled = true;
  showLoading();

  try {
    let response;

    if (activeTab === 'file') {
      if (!selectedFile) { showToast('Please select a file first.'); showIdle(); return; }
      const form = new FormData();
      form.append('file', selectedFile);
      response = await fetch(`${API_BASE}/api/review/file`, {
        method: 'POST',
        body: form,
      });

    } else if (activeTab === 'github') {
      const url = githubInput.value.trim();
      if (!url) { showToast('Please enter a GitHub URL.'); showIdle(); return; }
      response = await fetch(`${API_BASE}/api/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ github_url: url }),
      });

    } else {
      const code = codeInput.value.trim();
      if (!code) { showToast('Please enter some code.'); showIdle(); return; }
      const lang = languageSel.value || undefined;
      response = await fetch(`${API_BASE}/api/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code, language: lang }),
      });
    }

    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: response.statusText }));
      throw new Error(err.detail || `HTTP ${response.status}`);
    }

    const data = await response.json();
    renderResults(data);

  } catch (err) {
    stopPipelineAnimation();
    showIdle();
    showToast(`Error: ${err.message}`);
    console.error(err);
  } finally {
    reviewBtn.disabled = false;
  }
}

// ── Clear ─────────────────────────────────────────────────

function clearAll() {
  codeInput.value = '';
  updateLineNumbers();
  languageSel.value = '';
  githubInput.value = '';
  clearFile();
  showIdle();
  lastReport = '';
}

// ── Copy / download ───────────────────────────────────────

copyBtn.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(lastReport);
    showToast('Report copied to clipboard.');
  } catch {
    showToast('Copy failed — please select and copy manually.');
  }
});

downloadBtn.addEventListener('click', () => {
  const blob = new Blob([lastReport], { type: 'text/markdown' });
  const url  = URL.createObjectURL(blob);
  const a    = document.createElement('a');
  a.href     = url;
  a.download = 'code-review.md';
  a.click();
  URL.revokeObjectURL(url);
  showToast('Report downloaded.');
});

// ── Toast ─────────────────────────────────────────────────

let toastTimer = null;

function showToast(msg) {
  let toast = document.querySelector('.toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.className = 'toast';
    document.body.appendChild(toast);
  }
  toast.textContent = msg;
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 3000);
}

// ── Event listeners ───────────────────────────────────────

reviewBtn.addEventListener('click', runReview);
clearBtn.addEventListener('click', clearAll);

// Submit on Ctrl/Cmd+Enter inside the editor
codeInput.addEventListener('keydown', e => {
  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') runReview();
});

// ── Init ──────────────────────────────────────────────────

updateLineNumbers();
showIdle();
