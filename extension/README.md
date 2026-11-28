# FormSaathi — Chrome extension

Manifest V3, no build step (plain JS with JSDoc types) — load it unpacked as-is.

## What's working

- **Field detection** on the HEC e-services Degree Attestation form
  (`eservices.hec.gov.pk`): plain inputs/textareas, Angular Material dropdowns
  (`mat-select`), radio groups, and file inputs, following the fixes already
  found and written up in `manuals and docs/HEC_Portal_Field_Scan_Results.md`
  (ignore `mat-icon`/short headings for section detection; read the required
  asterisk from the label or Angular's own required-marker element, not just
  the label text; skip hidden duplicate inputs but always keep file inputs;
  treat the group's own first line of text as the question, not an option).
  Re-scans on a debounced `MutationObserver` so fields that load later (e.g.
  after selecting "Add Details of Degree") are picked up too.
- **Help icon + side panel**: focusing or hovering a field shows a small `?`
  button; focusing it (or clicking the button) opens a docked panel (an
  in-page floating panel, not Chrome's native `chrome.sidePanel` API — see
  "Design choices" below) showing status, explanation, example and citations,
  with an English/Urdu toggle.
- **Batched `/explain` calls**: newly-detected fields on a screen are batched
  (not one request per field) per `CONTRACT.md`, and results are cached
  client-side per `(label, section, lang)` so re-focusing a field already seen
  is instant and free.
- **Page fingerprint**: a simple hash of the detected fields' labels/sections,
  stored per page path; if it changes between visits, a dismissible banner
  warns the explanations may be stale.
- **Checks engine (partial)**: loads `GET /rules/{portal}` on startup and can
  run `required`/`pattern`/`length`/`allowed_values` rules against the live
  (never transmitted) field values via the "Review before submit" button in
  the panel footer. `date_range`, `cross_field_equality` and
  `conditional_required` rule types are recognised in the schema but not yet
  interpreted (always pass) — straightforward to add once `rules/` has real
  approved rules to test against.
- **Never reads or sends typed values** to the network — only labels,
  sections and kinds go to `/explain`; the checks engine reads a value only to
  run a rule locally in the browser.

## Design choices worth knowing about

- **Background service worker relays all backend calls.** A content script's
  `fetch()` runs in the *page's* context and is subject to the page's own
  Content-Security-Policy — a government/Angular site may well set a strict
  CSP that silently blocks any cross-origin request the content script makes
  directly. `background.js` does the actual `fetch()` to the backend (its own
  extension context, not subject to the page's CSP) and relays results back to
  `content.js` via `chrome.runtime.sendMessage`. If `/explain` calls seem to
  silently fail, check `chrome://extensions` → FormSaathi → "service worker"
  console first, not just the page console.
- **No npm/React/bundler.** This machine hit severe, repeated multi-minute
  network stalls installing large packages (pip, HuggingFace) earlier in this
  session; a dependency-free vanilla-JS extension that definitely loads beats
  a React+Vite build that might not finish installing. If the team wants to
  move to TypeScript + a real build later, the logic is already organized into
  small, mostly-pure functions (`findLabelFor`, `findSection`, `groupRadios`,
  `runRule`, ...) that should port over directly.
- **In-page floating panel, not `chrome.sidePanel`.** Chrome's native Side
  Panel API needs Chrome 114+/116+ depending on the call used, and opening it
  programmatically from a content-script-triggered event has extra
  permission/gesture requirements. A fixed-position docked `<div>` (see
  `content.css`) gets the same "side panel" UX immediately, with no API
  version risk.

## What's stubbed or not yet done

- The pre-submit review only runs the 4 rule types listed above.
- Old help-icon buttons for fields removed from the DOM (e.g. a wizard step
  that gets torn down) aren't cleaned up — they just stay invisible. Fine for
  a demo; worth a `MutationObserver` on removals before shipping.
- No icon files (`manifest.json` has no `icons` key) — Chrome will show its
  default puzzle-piece icon. Add `icons/icon16.png` etc. and the key back in
  `manifest.json` if the team wants a real logo.
- `options.html` only has a backend-URL field; no "test connection" button.

## Load it for testing

1. `chrome://extensions` → enable **Developer mode** (top-right) → **Load
   unpacked** → select this `extension/` folder.
2. Click the FormSaathi icon's "Details" → **Extension options** (or go to
   `chrome://extensions`, find FormSaathi, click "Details", then "Extension
   options") and set the backend URL (default `http://localhost:8000`) to
   wherever `backend/` is running — see `../backend/README.md`.
3. Start the backend, then open `https://eservices.hec.gov.pk/...` (any page
   of the Degree Attestation form) and sign in as normal. Focus any field —
   the `?` icon and the panel should appear.
4. To debug: `chrome://extensions` → FormSaathi → "service worker" link opens
   DevTools for `background.js`; the page's own DevTools console shows
   `content.js`'s `console.warn` output if the backend is unreachable.

## Verified against the live, authenticated HEC form (2026-11-28)

Signed in to `eservices.hec.gov.pk` and inspected the real Personal Details
form's DOM directly (read-only — no typing, no submitting). Three findings:

- **Required-marker lookup confirmed correct as-is.**
  `.mat-mdc-form-field-required-marker` correctly reports required/optional
  for every text/dropdown field (Title, First Name, Last Name, Date of Birth,
  Father Name, Address, Country, City, District all required; Middle Name,
  Postal Code optional). No change needed.
- **Section/heading detection confirmed correct as-is.** `findSection`'s real
  `HEADING_SELECTOR` only ever matches clean headings on this page ("Personal
  Info", "Contact Info", "Mailing Address", "Nationality Info"), exactly
  matching `evaluation/field_records.json`'s `section` values. (A broader,
  exploratory DOM query during this check also turned up an unrelated
  "info"-prefixed modal title — a false alarm, since `content.js`'s actual
  selector never matches that element.)
- **Radio-group container detection — found and fixed a real bug.** HEC's
  Marital Status / Gender radios are plain `<input type=radio>` +
  `label[for]` (not Angular Material at all), each wrapped in its own
  single-radio `div`. `groupRadios()`'s old fallback (`radio.closest("div")`)
  stopped at that immediate 1-radio wrapper, so every radio became its own
  singleton "group" instead of grouping Single/Married and Male/Female/Other
  together. Fixed by walking up to the nearest ancestor whose own radio count
  is more than one but less than the page's total radio count — verified by
  running the corrected logic directly against the live page: it now
  produces exactly "Marital Status" (Single, Married) and "Gender" (Male,
  Female, Other).

**Still not verified live:** the Detail of Degree(s), Attestation Details,
Document Upload and Verify Details tabs (only Personal Details was checked
this pass), the full help-icon/side-panel UI (checked the DOM structure the
JS depends on, not the rendered extension itself — loading it unpacked and
clicking through is still worth doing), and the checks engine against real
approved rules.
