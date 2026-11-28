# Changes since live-browser testing started

This covers everything committed between `9811932` ("Document live-verification
findings in extension/README.md" — the point where we'd just finished verifying
the extension against the real, authenticated HEC form) and the current `main`
(`b0a78d2`). If your checkout is from around when we started clicking through
the real HEC portal, `git pull` and read this to see what moved.

```
git log --oneline 9811932..HEAD
git diff --stat 9811932 HEAD
```

## New file

- **`manuals and docs/Portal-Manual.pdf`** — a 100-page HEC eServices manual
  that walks through every form end-to-end (Sign Up, Personal Details,
  Education, Attestation Details, Equivalence, Document Upload, Payment,
  etc.), not just one section like the other manuals. It's registered in
  `ingestion/sources.json` as source id `hec_portal_manual` and already
  ingested (chunked + embedded into the shared Supabase DB) — you don't need
  to re-run the ingestion pipeline yourself unless you're rebuilding the DB
  from scratch, since the chunks already exist for everyone hitting the same
  `DATABASE_URL`. Chunk count went from 169 → 394 (233 embedded).

## Modified files

### `ingestion/explain.py`
- Added three silent-failure fixes found while debugging a live "every field
  says Not documented" report that turned out to be caused by a concurrent
  evaluation run exhausting the free-tier Gemini quota: the confidence-gate
  retrieval call, the main LLM call, and the Urdu call now all log their
  exceptions instead of silently falling back (the Urdu call previously had
  no retry at all — now matches the English path's one retry).
- **New: `ai_fallback`.** When a field is "Not documented" (gate-skipped, no
  chunks, a failed call, or the grounded LLM itself saying so), `explain_field`
  now also asks the model for a disclosed, ungrounded best-effort guess from
  its own general knowledge — returns `None` if it has no reasonable basis to
  guess. This never touches `status`/`citations`; it's a separate field the
  UI must render visibly apart from the grounded explanation.

### `backend/app/{cache.py,models.py,main.py}`
- Threaded `ai_fallback` through the `explain_cache` table (new JSONB column,
  added via `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` so it's safe against
  the already-existing table) and the `/explain` response shape, for both
  the cache-hit and fresh-call code paths.

### `CONTRACT.md`
- Documents the new `ai_fallback` field in the `/explain` response: `null`
  for Supported/Partly, otherwise either `null` or
  `{"explanation": "...", "example": "..."}` — English-only, must be shown
  separate from the grounded explanation, not covered by the
  grounding/hallucination guarantees the rest of the contract makes.

### `extension/content.js` / `extension/content.css`
Several real bugs found only by testing against the live, authenticated form:

- **Removed the per-field "?" icon entirely.** It was fragile (hover/focus
  races, positioning on scroll) and looked cluttered. The side panel now
  opens directly when a field is focused — but only once, cleanly:
- **Added "minimize".** The panel used to reopen and cover the whole right
  side of the screen every time you clicked back into any field, even mid-typing.
  Minimizing is now a sticky "leave me alone" state: it tucks into a small
  edge handle and won't pop back open on its own until you click that handle.
  Closing (×) is different — it's a one-time dismissal, so the next field
  focus opens the panel normally again.
- **Fixed field detection on HEC's multi-step wizard.** Confirmed live: HEC
  pre-renders more than one step's copy of an identically-labelled field
  under the same heading (literally three separate "Address" elements existed
  in the DOM under "Contact Info" at once, hidden via CSS rather than
  removed) and only one is visible at a time. Two related bugs this caused:
  - Our `MutationObserver` only watches for DOM nodes being added/removed, so
    it never noticed a step becoming visible via a CSS-only toggle. Now
    rescans on every focus event, so a field is guaranteed to be registered
    by the time it's actually focused.
  - Once a field's `label+section` key was tracked under one copy, a
    different step's now-visible copy of the same label was permanently
    ignored. Now replaces the tracked element if the previously-stored one
    has gone invisible.
  - **This is still being actively debugged as of this commit** — see
    "Known open issue" below.
- **Fixed the "this HEC page looks different" banner firing on nearly every
  tab switch.** It compared one scan's visible fields against the end of the
  last visit's, but different wizard steps legitimately show different
  fields — that's normal navigation, not a sign HEC changed anything. Now
  accumulates every field key seen across the whole page load, debounces 3s,
  and only warns if something from last visit's full set is genuinely gone.
- Added a `[FormSaathi] no label found for this field` console warning for
  any input/dropdown we can't find a label for, and a
  `window.__formsaathi_debug__` hook (`trackedFields`, `scanFields()`,
  `findTrackedFieldFor()`, `panelMinimized()`, `currentPanelKey()`) for
  inspecting live tracking state from the page's own DevTools console —
  content scripts run in an isolated JS world, so this state is otherwise
  invisible there even though the DOM is shared.

### `README.md`
- Updated chunk/source counts (14→15 sources, 169→394 chunks, 111→233 embedded)
  to reflect the new manual.

### `evaluation/error_analysis.md`
- Documented (and reverted) a broad prompt-fix attempt for the "Partly"
  status category that fixed one test case but caused a 6x increase in
  hallucination rate elsewhere — kept for the record, not an active change.

## Known open issue (not yet resolved)

The Address field on the live Contact Info section still isn't reliably
triggering the panel for one tester, despite the duplicate-element fix above
targeting exactly that scenario and the debug hook confirming the field is
visible, labelled correctly, and receiving real DOM focus events. Still
narrowing down whether `findTrackedFieldFor` is failing to match it at
click-time. If you hit the same thing, `window.__formsaathi_debug__` is the
place to start digging.
