/**
 * FormSaathi content script — runs only on eservices.hec.gov.pk.
 *
 * Detects form fields (Angular Material app: inputs, textareas, mat-select
 * "dropdowns", radio groups, file inputs), shows a help icon on focus/hover,
 * and displays an explanation/status/citation/Urdu side panel fetched from
 * the backend's POST /explain. Reads only labels and structure — it never
 * reads or sends a field's typed value to the network. The checks engine
 * (section 5) is the only thing allowed to read a typed value, and only to
 * run rules locally in the browser.
 *
 * No build step: plain JS with JSDoc types, so "load unpacked" works as-is.
 */

(() => {
  "use strict";

  const DEFAULT_BACKEND_URL = "http://localhost:8000";
  const PORTAL = "hec_attestation";
  const RESCAN_DEBOUNCE_MS = 400;
  const BATCH_DEBOUNCE_MS = 600;

  /** @typedef {{element: Element, key: string, label: string, section: string, kind: string, required: boolean}} FieldInfo */

  /** @type {Map<string, FieldInfo>} keyed by "label|||section" */
  const trackedFields = new Map();
  /** @type {Map<string, object>} explain results cache, keyed by "label|||section|||lang" */
  const resultCache = new Map();
  /** @type {Set<string>} field keys queued for the next batch call */
  let pendingBatchKeys = new Set();
  let batchTimer = null;
  let rescanTimer = null;
  let backendUrl = DEFAULT_BACKEND_URL;
  let approvedRules = [];
  let currentPanelKey = null;

  chrome.storage.sync.get(["backendUrl"], (result) => {
    if (result.backendUrl) backendUrl = result.backendUrl;
  });

  // ---------- field key helpers ----------

  function fieldKey(label, section) {
    return `${label}|||${section}`;
  }

  function cacheKey(label, section, lang) {
    return `${label}|||${section}|||${lang}`;
  }

  // ---------- label / section extraction ----------

  function stripRequiredMarker(text) {
    return (text || "").replace(/\*\s*$/, "").trim();
  }

  function isMeaninglessHeading(el) {
    if (!el) return true;
    if (el.closest && el.closest("mat-icon")) return true;
    const text = (el.textContent || "").trim();
    return text.length < 5;
  }

  /** Nearest preceding heading-like text, in document order, skipping mat-icons and short text. */
  function findSection(fieldEl) {
    const HEADING_SELECTOR =
      "h1, h2, h3, h4, h5, h6, mat-card-title, .mat-card-title, legend, [class*='section-title'], [class*='card-title']";
    const headings = Array.from(document.querySelectorAll(HEADING_SELECTOR)).filter(
      (h) => !isMeaninglessHeading(h)
    );
    const position = fieldEl.compareDocumentPosition.bind(fieldEl);
    let best = null;
    for (const h of headings) {
      // h must come before fieldEl in the document
      // eslint-disable-next-line no-bitwise
      if (position(h) & Node.DOCUMENT_POSITION_PRECEDING) {
        best = h;
      } else {
        break;
      }
    }
    return best ? best.textContent.trim() : "General";
  }

  function findLabelFor(el) {
    if (el.id) {
      const labelEl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (labelEl && labelEl.textContent.trim()) return labelEl.textContent.trim();
    }
    const ariaLabel = el.getAttribute("aria-label");
    if (ariaLabel && ariaLabel.trim()) return ariaLabel.trim();
    const ariaLabelledBy = el.getAttribute("aria-labelledby");
    if (ariaLabelledBy) {
      const ref = document.getElementById(ariaLabelledBy);
      if (ref && ref.textContent.trim()) return ref.textContent.trim();
    }
    // Angular Material: the visible label usually lives in a sibling/ancestor mat-label.
    const formField = el.closest("mat-form-field, .mat-mdc-form-field, .mat-form-field");
    if (formField) {
      const matLabel = formField.querySelector("mat-label, .mat-mdc-form-field-label, .mat-form-field-label");
      if (matLabel && matLabel.textContent.trim()) return matLabel.textContent.trim();
    }
    const placeholder = el.getAttribute("placeholder");
    if (placeholder && placeholder.trim()) return placeholder.trim();
    // Last resort: nearest preceding text node within the same form field wrapper.
    const container = el.closest("mat-form-field, .mat-mdc-form-field, div") || el.parentElement;
    if (container) {
      const text = Array.from(container.childNodes)
        .filter((n) => n.nodeType === Node.TEXT_NODE)
        .map((n) => n.textContent.trim())
        .find((t) => t.length > 0);
      if (text) return text;
    }
    return "";
  }

  function isElementVisible(el) {
    if (!(el instanceof HTMLElement)) return false;
    if (el.offsetParent !== null) return true;
    const style = window.getComputedStyle(el);
    return style.display !== "none" && style.visibility !== "hidden";
  }

  function hasRequiredMarker(el, rawLabelText) {
    if (/\*\s*$/.test(rawLabelText || "")) return true;
    if (el.required || el.getAttribute("aria-required") === "true") return true;
    // Angular Material renders the asterisk as a separate span, not inside the label text.
    const formField = el.closest("mat-form-field, .mat-mdc-form-field, .mat-form-field");
    if (formField && formField.querySelector(".mat-mdc-form-field-required-marker, .mat-form-field-required-marker")) {
      return true;
    }
    return false;
  }

  // ---------- radio group handling ----------

  /** Live-site finding (2026-11-28): HEC's Marital Status / Gender radios are plain
   * <input type=radio> + label[for], NOT Angular Material mat-radio-group, each wrapped
   * in its own single-radio div (div.form-group.custom-radio...) -- radio.closest("div")
   * stops at that immediate wrapper, so every radio became its own 1-option "group".
   * The real group boundary is a few levels further up (div.col-lg-4...custom-feild-wrapper,
   * containing exactly that group's radios and its question text as the first text node) --
   * found here as the nearest ancestor whose own radio count is more than one but not the
   * whole page's count (which would merge unrelated groups together). */
  function findRadioGroupContainer(radio, totalRadioCount) {
    const matGroup = radio.closest("mat-radio-group, [role='radiogroup']");
    if (matGroup) return matGroup;
    let el = radio.parentElement;
    while (el && el !== document.body) {
      const count = el.querySelectorAll("input[type=radio]").length;
      if (count > 1 && count < totalRadioCount) return el;
      el = el.parentElement;
    }
    return radio.closest("div") || radio.parentElement;
  }

  function groupRadios(radios) {
    const groups = new Map(); // container -> radio[]
    const totalRadioCount = document.querySelectorAll("input[type=radio]").length;
    for (const radio of radios) {
      const container = findRadioGroupContainer(radio, totalRadioCount);
      if (!groups.has(container)) groups.set(container, []);
      groups.get(container).push(radio);
    }
    return groups;
  }

  function findGroupQuestion(container, firstRadio) {
    // The question is the first line of text inside the container that appears
    // before the first radio option, not an option label itself.
    const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      const text = node.textContent.trim();
      if (text.length >= 3 && !node.parentElement.closest("mat-icon")) {
        // stop once we reach text that is inside/after the first radio's own label
        if (firstRadio && firstRadio.compareDocumentPosition(node.parentElement) & Node.DOCUMENT_POSITION_PRECEDING) {
          return text;
        }
      }
    }
    return findSection(firstRadio);
  }

  // ---------- main scan ----------

  function scanFields() {
    const seenKeys = new Set();
    const newFields = [];

    // Plain inputs and textareas (exclude radio/checkbox/hidden here; handled separately)
    const inputSelector = "input:not([type=radio]):not([type=checkbox]):not([type=hidden]), textarea";
    document.querySelectorAll(inputSelector).forEach((el) => {
      const isFile = el.type === "file";
      const visible = isElementVisible(el);
      if (!visible && !isFile) return; // skip hidden duplicates, except file inputs

      let rawLabel = findLabelFor(el);
      let label = stripRequiredMarker(rawLabel);
      if (isFile && /edit\s*picture|^edit$/i.test(label)) label = "Profile picture";
      if (!label) return;

      const section = findSection(el);
      const key = fieldKey(label, section);
      if (seenKeys.has(key)) return;
      seenKeys.add(key);

      registerField(el, key, label, section, el.tagName === "TEXTAREA" ? "textarea" : isFile ? "file" : "input", hasRequiredMarker(el, rawLabel), newFields);
    });

    // Angular Material dropdowns
    document.querySelectorAll("mat-select, [role='combobox']").forEach((el) => {
      if (!isElementVisible(el)) return;
      const rawLabel = findLabelFor(el);
      const label = stripRequiredMarker(rawLabel);
      if (!label) return;
      const section = findSection(el);
      const key = fieldKey(label, section);
      if (seenKeys.has(key)) return;
      seenKeys.add(key);
      registerField(el, key, label, section, "dropdown", hasRequiredMarker(el, rawLabel), newFields);
    });

    // Radio groups
    const radios = Array.from(document.querySelectorAll("input[type=radio]")).filter(isElementVisible);
    const groups = groupRadios(radios);
    groups.forEach((groupRadios_, container) => {
      const first = groupRadios_[0];
      const question = stripRequiredMarker(findGroupQuestion(container, first));
      if (!question) return;
      const section = findSection(first);
      const key = fieldKey(question, section);
      if (seenKeys.has(key)) return;
      seenKeys.add(key);
      registerField(container, key, question, section, "radio group", groupRadios_.some((r) => r.required), newFields);
    });

    if (newFields.length > 0) queueBatch(newFields);
    checkFingerprint(seenKeys);
  }

  function registerField(element, key, label, section, kind, required, newFieldsOut) {
    if (trackedFields.has(key)) return; // already tracked from an earlier scan
    /** @type {FieldInfo} */
    const info = { element, key, label, section, kind, required };
    trackedFields.set(key, info);
    attachHelpIcon(info);
    newFieldsOut.push(info);
  }

  // ---------- help icon + panel ----------

  function attachHelpIcon(info) {
    const icon = document.createElement("button");
    icon.className = "formsaathi-help-icon";
    icon.type = "button";
    icon.title = "Explain this field";
    icon.textContent = "?";
    icon.style.display = "none";
    icon.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      openPanel(info.key);
    });
    document.body.appendChild(icon);

    const show = () => positionIcon(icon, info.element, true);
    const hide = () => {
      if (!icon.matches(":hover")) icon.style.display = "none";
    };
    info.element.addEventListener("focus", show, true);
    info.element.addEventListener("mouseenter", show, true);
    info.element.addEventListener("blur", hide, true);
    info.element.addEventListener("mouseleave", hide, true);
    info.element.addEventListener("focus", () => openPanel(info.key), true);

    info._icon = icon;
  }

  function positionIcon(icon, element, visible) {
    const rect = element.getBoundingClientRect();
    icon.style.position = "fixed";
    icon.style.top = `${rect.top + rect.height / 2 - 10}px`;
    icon.style.left = `${rect.right + 6}px`;
    icon.style.display = visible ? "flex" : "none";
  }

  function ensurePanel() {
    let panel = document.getElementById("formsaathi-panel");
    if (panel) return panel;
    panel = document.createElement("div");
    panel.id = "formsaathi-panel";
    panel.innerHTML = `
      <div class="fs-panel-header">
        <span class="fs-panel-title">FormSaathi</span>
        <button class="fs-lang-toggle" data-lang="en">اردو</button>
        <button class="fs-close" title="Close">&times;</button>
      </div>
      <div class="fs-panel-body">
        <p class="fs-empty">Focus a field on the form to see its explanation here.</p>
      </div>
      <div class="fs-panel-footer">
        <button class="fs-review-btn">Review before submit</button>
      </div>`;
    document.body.appendChild(panel);
    panel.querySelector(".fs-close").addEventListener("click", () => {
      panel.classList.remove("open");
    });
    panel.querySelector(".fs-lang-toggle").addEventListener("click", (e) => {
      const btn = e.currentTarget;
      const nextLang = btn.dataset.lang === "en" ? "ur" : "en";
      btn.dataset.lang = nextLang;
      btn.textContent = nextLang === "en" ? "اردو" : "English";
      if (currentPanelKey) renderPanel(currentPanelKey, nextLang);
    });
    panel.querySelector(".fs-review-btn").addEventListener("click", runPreSubmitReview);
    return panel;
  }

  function openPanel(key) {
    const panel = ensurePanel();
    panel.classList.add("open");
    currentPanelKey = key;
    const lang = panel.querySelector(".fs-lang-toggle").dataset.lang;
    renderPanel(key, lang);
  }

  function statusClass(status) {
    if (status === "Supported") return "fs-status-ok";
    if (status === "Partly") return "fs-status-partial";
    return "fs-status-none";
  }

  function renderPanel(key, lang) {
    const panel = ensurePanel();
    const body = panel.querySelector(".fs-panel-body");
    const info = trackedFields.get(key);
    if (!info) return;

    const cached = resultCache.get(cacheKey(info.label, info.section, lang));
    panel.querySelector(".fs-panel-title").textContent = info.label;

    if (!cached) {
      body.innerHTML = `<p class="fs-loading">Looking this up…</p>`;
      fetchExplain([info], lang).then(() => renderPanel(key, lang));
      return;
    }

    const citations = (cached.citations || [])
      .map((c) => `<span class="fs-citation">${escapeHtml(c)}</span>`)
      .join(" ");
    body.innerHTML = `
      <div class="fs-status ${statusClass(cached.status)}">${escapeHtml(cached.status)}</div>
      <p class="fs-explanation">${escapeHtml(cached.explanation || "")}</p>
      ${cached.example ? `<p class="fs-example"><strong>Example:</strong> ${escapeHtml(cached.example)}</p>` : ""}
      ${citations ? `<div class="fs-citations">${citations}</div>` : ""}
    `;
  }

  function escapeHtml(s) {
    const div = document.createElement("div");
    div.textContent = s;
    return div.innerHTML;
  }

  // ---------- backend calls ----------

  function queueBatch(fields) {
    for (const f of fields) pendingBatchKeys.add(f.key);
    clearTimeout(batchTimer);
    batchTimer = setTimeout(flushBatch, BATCH_DEBOUNCE_MS);
  }

  function flushBatch() {
    const keys = Array.from(pendingBatchKeys);
    pendingBatchKeys = new Set();
    if (keys.length === 0) return;
    const infos = keys.map((k) => trackedFields.get(k)).filter(Boolean);
    fetchExplain(infos, "en");
  }

  function sendToBackground(message) {
    return new Promise((resolve) => {
      chrome.runtime.sendMessage(message, (response) => {
        if (chrome.runtime.lastError) {
          resolve({ ok: false, error: chrome.runtime.lastError.message });
          return;
        }
        resolve(response || { ok: false, error: "no response from background script" });
      });
    });
  }

  async function fetchExplain(infos, lang) {
    const toFetch = infos.filter((info) => !resultCache.has(cacheKey(info.label, info.section, lang)));
    if (toFetch.length === 0) return;

    const response = await sendToBackground({
      type: "FS_FETCH_EXPLAIN",
      backendUrl,
      portal: PORTAL,
      lang,
      fields: toFetch.map((info) => ({ label: info.label, section: info.section })),
    });

    if (response.ok) {
      (response.data.results || []).forEach((result, i) => {
        const info = toFetch[i];
        resultCache.set(cacheKey(info.label, info.section, lang), result);
      });
    } else {
      console.warn("[FormSaathi] /explain request failed; is the backend running?", response.error);
      toFetch.forEach((info) => {
        resultCache.set(cacheKey(info.label, info.section, lang), {
          status: "Not documented",
          explanation: "FormSaathi could not reach the backend. Start it and refresh the page.",
          citations: [],
        });
      });
    }
    if (currentPanelKey) {
      const panel = ensurePanel();
      renderPanel(currentPanelKey, panel.querySelector(".fs-lang-toggle").dataset.lang);
    }
  }

  // ---------- page fingerprint ----------

  function simpleHash(str) {
    let h = 0;
    for (let i = 0; i < str.length; i++) {
      h = (Math.imul(31, h) + str.charCodeAt(i)) | 0;
    }
    return h.toString(36);
  }

  function checkFingerprint(seenKeys) {
    const sortedKeys = Array.from(seenKeys).sort();
    const fingerprint = simpleHash(sortedKeys.join("|"));
    const storageKey = `fs_fingerprint_${location.pathname}`;
    chrome.storage.local.get([storageKey], (result) => {
      const previous = result[storageKey];
      if (previous && previous !== fingerprint) {
        showFingerprintWarning();
      }
      chrome.storage.local.set({ [storageKey]: fingerprint });
    });
  }

  function showFingerprintWarning() {
    if (document.getElementById("formsaathi-fingerprint-warning")) return;
    const banner = document.createElement("div");
    banner.id = "formsaathi-fingerprint-warning";
    banner.innerHTML = `This HEC page looks different from last time FormSaathi checked it — explanations may be out of date. <button>Dismiss</button>`;
    banner.querySelector("button").addEventListener("click", () => banner.remove());
    document.body.appendChild(banner);
  }

  // ---------- checks engine (rules run locally, never sent anywhere) ----------

  function loadApprovedRules() {
    sendToBackground({ type: "FS_FETCH_RULES", backendUrl, portal: PORTAL }).then((response) => {
      approvedRules = response.ok ? response.data.rules || [] : [];
    });
  }

  /** Runs one rule against a value. Returns null if it passes, or an error string. */
  function runRule(rule, value) {
    const v = value == null ? "" : String(value);
    switch (rule.type) {
      case "required":
        return v.trim() ? null : "This field is required.";
      case "pattern":
        return new RegExp(rule.value).test(v) ? null : `Expected format: ${rule.value}`;
      case "length": {
        const [min, max] = rule.value.split("-").map(Number);
        return v.length >= min && v.length <= max ? null : `Length must be ${rule.value} characters.`;
      }
      case "allowed_values": {
        const allowed = rule.value.split("|");
        return allowed.includes(v) ? null : `Must be one of: ${rule.value}`;
      }
      default:
        return null; // date_range / cross_field_equality / conditional_required: left for a later pass
    }
  }

  const fieldIdCache = new Map(); // label -> field_id|null, so repeated labels don't re-hit the backend

  /** Resolves a page label to the field_id its approved rules are keyed by (CONTRACT.md's
   * /match-field). A raw label like "Profile Picture" essentially never equals a rule's
   * field key ("profile_picture") except by coincidence, which plain string comparison
   * relied on before this existed. */
  async function fieldIdForLabel(label) {
    if (fieldIdCache.has(label)) return fieldIdCache.get(label);
    const response = await sendToBackground({ type: "FS_MATCH_FIELD", backendUrl, label });
    const fieldId = response.ok ? response.data.field_id : null;
    fieldIdCache.set(label, fieldId);
    return fieldId;
  }

  async function rulesForLabel(label) {
    const fieldId = await fieldIdForLabel(label);
    if (!fieldId) return [];
    return approvedRules.filter((r) => r.field === fieldId);
  }

  async function runPreSubmitReview() {
    const issues = [];
    const candidates = Array.from(trackedFields.values()).filter(
      (info) => info.element instanceof HTMLInputElement || info.element instanceof HTMLTextAreaElement
    );
    await Promise.all(
      candidates.map(async (info) => {
        const rules = await rulesForLabel(info.label);
        for (const rule of rules) {
          const error = runRule(rule, info.element.value);
          if (error) issues.push(`${info.label}: ${error}`);
        }
      })
    );
    const panel = ensurePanel();
    panel.classList.add("open");
    const body = panel.querySelector(".fs-panel-body");
    panel.querySelector(".fs-panel-title").textContent = "Pre-submit review";
    body.innerHTML =
      issues.length === 0
        ? `<p class="fs-empty">No issues found by the checks we ran. This does not guarantee HEC will accept the form.</p>`
        : `<ul class="fs-issue-list">${issues.map((i) => `<li>${escapeHtml(i)}</li>`).join("")}</ul>`;
  }

  // ---------- boot ----------

  function debouncedRescan() {
    clearTimeout(rescanTimer);
    rescanTimer = setTimeout(scanFields, RESCAN_DEBOUNCE_MS);
  }

  loadApprovedRules();
  scanFields();
  new MutationObserver(debouncedRescan).observe(document.body, { childList: true, subtree: true });
})();
