/**
 * Background service worker. Content-script fetch() calls run in the page's own
 * context and are subject to the PAGE's Content-Security-Policy, which a strict
 * gov/Angular site may well set to block cross-origin requests entirely — so all
 * backend network calls are made here instead, in the extension's own context,
 * and relayed back to the content script by message.
 */

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === "FS_FETCH_EXPLAIN") {
    fetchJson(`${message.backendUrl}/explain`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ portal: message.portal, lang: message.lang, fields: message.fields }),
    })
      .then((data) => sendResponse({ ok: true, data }))
      .catch((err) => sendResponse({ ok: false, error: String(err) }));
    return true; // keep the message channel open for the async sendResponse
  }

  if (message.type === "FS_FETCH_RULES") {
    fetchJson(`${message.backendUrl}/rules/${message.portal}`)
      .then((data) => sendResponse({ ok: true, data }))
      .catch((err) => sendResponse({ ok: false, error: String(err) }));
    return true;
  }

  if (message.type === "FS_MATCH_FIELD") {
    fetchJson(`${message.backendUrl}/match-field`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ label: message.label }),
    })
      .then((data) => sendResponse({ ok: true, data }))
      .catch((err) => sendResponse({ ok: false, error: String(err) }));
    return true;
  }

  return false;
});

async function fetchJson(url, options) {
  const resp = await fetch(url, options);
  if (!resp.ok) throw new Error(`backend returned ${resp.status}`);
  return resp.json();
}
