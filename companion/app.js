// FormSaathi companion site — vanilla JS, no build step.
// Serve from the REPOSITORY ROOT (not from companion/) so relative fetches below
// reach ../evaluation, ../rules, etc. See companion/README.md for the exact command.

const DEFAULT_BACKEND = localStorage.getItem("fs_backend_url") || window.FS_BACKEND_URL || "http://localhost:8000";
const BACKEND_TIMEOUT_MS = 45000; // cold start (model load) plus a Gemini call can take 15s+

let testSet = null;
let explanationResults = null;
let fieldRecords = null;

async function tryFetchJson(path) {
  try {
    const res = await fetch(path);
    if (!res.ok) return null;
    return await res.json();
  } catch (e) {
    return null;
  }
}

async function loadStaticData() {
  [testSet, explanationResults, fieldRecords] = await Promise.all([
    tryFetchJson("../evaluation/explanation_test_set.json"),
    tryFetchJson("../evaluation/explanation_results.json"),
    tryFetchJson("../evaluation/field_records.json"),
  ]);
}

// ---------- Nav ----------
function showView(name) {
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${name}`));
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
}

// ---------- Demo tab ----------
function populateQuestionPicker() {
  const select = document.getElementById("question-picker");
  if (!testSet) {
    select.innerHTML = '<option value="">(no cached question list found)</option>';
    return;
  }
  select.innerHTML =
    '<option value="">— pick a sample question, or type your own below —</option>' +
    testSet.items.map((it) => `<option value="${it.id}">${escapeHtml(it.question)}</option>`).join("");
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

let currentLang = "en";

function setLang(lang) {
  currentLang = lang;
  document.querySelectorAll(".lang-toggle button").forEach((b) => b.classList.toggle("active", b.dataset.lang === lang));
}

async function askBackend(question) {
  const backendUrl = document.getElementById("backend-url").value.trim() || DEFAULT_BACKEND;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), BACKEND_TIMEOUT_MS);
  try {
    const res = await fetch(`${backendUrl}/explain`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        portal: "hec_attestation",
        lang: currentLang,
        fields: [{ label: question, section: null }],
      }),
      signal: controller.signal,
    });
    clearTimeout(timeout);
    if (!res.ok) return null;
    const data = await res.json();
    return data.results && data.results[0] ? { ...data.results[0], source: "live" } : null;
  } catch (e) {
    clearTimeout(timeout);
    return null;
  }
}

function findStaticResult(questionId) {
  if (!explanationResults || !questionId) return null;
  const r = explanationResults.rag_results.find((x) => x.id === questionId);
  if (!r) return null;
  const q = testSet.items.find((it) => it.id === questionId);
  return {
    label: q ? q.question : questionId,
    explanation:
      r.predicted_status === "Not documented"
        ? "The available sources do not document this field."
        : "(explanation text isn't stored in explanation_results.json — only status/citations are. Run the backend for the live wording, or re-run ingestion/explain.py directly.)",
    status: r.predicted_status,
    citations: r.citations || [],
    source: "static",
  };
}

function statusBadgeClass(status) {
  if (status === "Unavailable") return "busy";
  if (status === "Supported") return "supported";
  if (status === "Partly") return "partly";
  return "not-documented";
}

function renderResult(result, usedStatic) {
  const box = document.getElementById("result-box");
  if (!result) {
    box.innerHTML = `<div class="empty-state">No live backend reachable and no cached result for this question.<br>
      Start the backend (see <code>backend/README.md</code>) for live answers, or pick one of the sample questions above.</div>`;
    return;
  }
  const badge = usedStatic
    ? '<span class="badge static">STATIC (last eval run)</span>'
    : result.cached
    ? '<span class="badge cached">CACHED</span>'
    : '<span class="badge live">LIVE</span>';
  const statusBadge = `<span class="badge ${statusBadgeClass(result.status)}">${escapeHtml(result.status)}</span>`;
  const citations = (result.citations || [])
    .map((c) => `<span class="citation-chip"><code>${escapeHtml(c)}</code></span>`)
    .join("");
  const passagesHtml = (result.passages || []).length
    ? `<div class="result-meta">From the HEC documents:</div>` +
      result.passages
        .map(
          (p) => `<div class="passage"><code>${escapeHtml(p.chunk_id)}${p.page ? ` · p.${escapeHtml(String(p.page))}` : ""}</code><div>${escapeHtml(p.text)}</div></div>`
        )
        .join("")
    : "";
  box.innerHTML = `
    <div class="row">${badge} ${statusBadge}${result.latency_ms ? `<span class="result-meta">${result.latency_ms.toFixed(0)} ms</span>` : ""}</div>
    <div class="result-explanation">${escapeHtml(result.explanation || "")}</div>
    ${result.example ? `<div class="result-meta">Example: ${escapeHtml(result.example)}</div>` : ""}
    ${passagesHtml}
    <div class="citations">${citations || '<span class="result-meta">No citations.</span>'}</div>
  `;
}

async function handleAsk() {
  const picker = document.getElementById("question-picker");
  const freeText = document.getElementById("question-text").value.trim();
  const question = freeText || (picker.value ? picker.options[picker.selectedIndex].text : "");
  if (!question) return;

  const btn = document.getElementById("ask-btn");
  btn.disabled = true;
  btn.textContent = "Asking...";
  document.getElementById("result-box").innerHTML = '<div class="empty-state">Checking backend...</div>';

  const live = await askBackend(question);
  if (live) {
    renderResult(live, false);
  } else {
    const staticResult = findStaticResult(picker.value);
    renderResult(staticResult, true);
  }
  btn.disabled = false;
  btn.textContent = "Ask";
}

// ---------- Field coverage tab ----------
function renderFieldCoverage() {
  const container = document.getElementById("coverage-table");
  if (!fieldRecords) {
    container.innerHTML = '<div class="empty-state">evaluation/field_records.json not found.</div>';
    return;
  }
  const tabFilter = document.getElementById("tab-filter");
  const tabs = [...new Set(fieldRecords.fields.map((f) => f.tab))];
  if (tabFilter.options.length <= 1) {
    tabFilter.innerHTML = '<option value="">All tabs</option>' + tabs.map((t) => `<option value="${t}">${t}</option>`).join("");
  }
  const selectedTab = tabFilter.value;
  const rows = fieldRecords.fields
    .filter((f) => !selectedTab || f.tab === selectedTab)
    .map(
      (f) => `<tr>
        <td>${escapeHtml(f.label)}</td>
        <td>${escapeHtml(f.tab)}</td>
        <td>${escapeHtml(f.kind)}</td>
        <td>${f.required === true ? "yes" : f.required === false ? "no" : "?"}</td>
        <td>${f.dom_confirmed ? "yes" : "no"}</td>
        <td><span class="badge ${statusBadgeClass(f.coverage_status)}">${escapeHtml(f.coverage_status)}</span></td>
      </tr>`
    )
    .join("");
  container.innerHTML = `
    <table>
      <thead><tr><th>Label</th><th>Tab</th><th>Kind</th><th>Required</th><th>DOM confirmed</th><th>Coverage</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>`;
}

function formatRuleValue(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

// ---------- Admin / rules tab ----------
async function renderRulesAdmin() {
  const container = document.getElementById("rules-admin");
  const [approved, draft] = await Promise.all([
    tryFetchJson("../rules/approved_rules.json"),
    tryFetchJson("../rules/draft_rules.json"),
  ]);
  if (!approved && !draft) {
    container.innerHTML =
      '<div class="empty-state">No rules files found yet at rules/approved_rules.json or rules/draft_rules.json.<br>This view will populate once the rule compiler has run.</div>';
    return;
  }
  const renderList = (rules, label) => {
    if (!rules || !rules.length) return `<p class="note">No ${label} rules.</p>`;
    const rows = rules
      .map(
        (r) => `<tr>
          <td><code>${escapeHtml(r.field || "")}</code></td>
          <td>${escapeHtml(r.type || "")}</td>
          <td><code>${escapeHtml(formatRuleValue(r.value))}</code></td>
          <td class="result-meta">${escapeHtml(r.source || "")}</td>
        </tr>`
      )
      .join("");
    return `<table><thead><tr><th>Field</th><th>Type</th><th>Value</th><th>Source</th></tr></thead><tbody>${rows}</tbody></table>`;
  };
  container.innerHTML = `
    <h3 style="font-size:1rem;">Approved rules${approved ? ` (${(approved.rules || approved).length || 0})` : ""}</h3>
    ${renderList(approved && (approved.rules || approved), "approved")}
    <h3 style="font-size:1rem; margin-top:1.2rem;">Draft rules (pending review)${draft ? ` (${(draft.rules || draft).length || 0})` : ""}</h3>
    ${renderList(draft && (draft.rules || draft), "draft")}
  `;
}

// ---------- Init ----------
async function init() {
  document.getElementById("backend-url").value = DEFAULT_BACKEND;
  document.getElementById("backend-url").addEventListener("change", (e) => {
    localStorage.setItem("fs_backend_url", e.target.value.trim());
  });

  document.querySelectorAll("nav button").forEach((b) =>
    b.addEventListener("click", () => showView(b.dataset.view))
  );
  document.querySelectorAll(".lang-toggle button").forEach((b) =>
    b.addEventListener("click", () => setLang(b.dataset.lang))
  );

  document.getElementById("ask-btn").addEventListener("click", handleAsk);
  document.getElementById("question-picker").addEventListener("change", (e) => {
    document.getElementById("question-text").value = "";
  });
  document.getElementById("tab-filter").addEventListener("change", renderFieldCoverage);

  await loadStaticData();
  populateQuestionPicker();
  renderFieldCoverage();
  renderRulesAdmin();
}

document.addEventListener("DOMContentLoaded", init);
