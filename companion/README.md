# FormSaathi companion site

A dependency-free static page (vanilla HTML/CSS/JS, no npm/build step) with four
views: **Demo** (ask a question, calls the backend live or falls back to the last
evaluation run), **Results dashboard** (embeds `evaluation/dashboard.html`),
**Field coverage** (browses `evaluation/field_records.json`), and **Rules (admin)**
(reads `rules/approved_rules.json` / `rules/draft_rules.json`, read-only — no
approve/reject UI in this pass).

## Why not Next.js on Vercel (the original plan)

Attempted it first. `node --version` and `npm --version` both failed on this
machine (the installed `node`/`npm` under `nvm4w` are broken — `node --version`
printed a shell error instead of a version), and this same machine had severe,
repeated multi-minute network stalls installing large packages earlier in this
session (torch, a HuggingFace model, several npm-ecosystem-scale downloads would
carry the same risk). Rather than burn the time budget on `npm create next-app`
possibly hanging, built a plain static page instead — it needs nothing but Python
(already used throughout this repo) to serve, and nothing to build.

If/when Node works in your environment, a real Next.js rewrite is still a
reasonable upgrade (SSR-fetched data instead of client-side `fetch`, a
proper rule-approve/reject form backed by `POST`/`PATCH` endpoints on the backend
rather than read-only JSON, hot reload) — this page's `app.js` already isolates
the data-fetching and rendering logic per view, so porting it to React components
is mostly a copy/paste job, not a rewrite from scratch.

## Run it

Static `fetch()` calls to local files are blocked under `file://` by most browsers'
CORS rules, and this page's data lives one level up (`../evaluation/...`,
`../rules/...`), so **serve it from the repository root**, not from inside
`companion/`:

```bash
# from the repository root (the folder containing companion/, evaluation/, etc.)
python -m http.server 5500
```

Then open **http://localhost:5500/companion/index.html** (not `.../companion/` —
some static servers don't auto-resolve `index.html` on a bare directory URL).

- With no backend running: Demo falls back to `evaluation/explanation_results.json`
  for the 48 sample questions (status + citations only — that file doesn't store
  explanation text, only the eval harness's scored fields, so a genuinely new/free-typed
  question shows "no cached result, start the backend" rather than a fake answer).
- With the backend running (see `backend/README.md`), set its URL in the Demo tab's
  "Backend URL" field if it's not on `http://localhost:8000`, and every question —
  typed or picked — gets a live `POST /explain` call per `CONTRACT.md`.

## Known gaps (time-boxed, not done in this pass)

- No write-back for rule approval (admin view is read-only).
- Not verified against a running backend — `app.js`'s `askBackend()` matches
  `CONTRACT.md`'s request/response shape exactly, but I could not start a local
  HTTP server to click-test end to end (tool permission denied in this run); please
  smoke-test once the backend is up.
- No automated tests.
