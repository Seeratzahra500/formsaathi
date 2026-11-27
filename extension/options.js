/** Options page: stores the backend base URL in chrome.storage.sync. */

const DEFAULT_BACKEND_URL = "http://localhost:8000";
const input = document.getElementById("backendUrl");
const status = document.getElementById("status");

chrome.storage.sync.get(["backendUrl"], (result) => {
  input.value = result.backendUrl || DEFAULT_BACKEND_URL;
});

document.getElementById("save").addEventListener("click", () => {
  const url = input.value.trim() || DEFAULT_BACKEND_URL;
  chrome.storage.sync.set({ backendUrl: url }, () => {
    status.textContent = "Saved.";
    setTimeout(() => { status.textContent = ""; }, 1500);
  });
});
