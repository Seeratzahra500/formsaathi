# FormSaathi backend

FastAPI service implementing the API in `../CONTRACT.md`: `POST /explain`,
`GET /rules/{portal}`, `GET /checklist/{portal}`, `POST /email-checklist`,
`POST /match-field`.

It wraps `ingestion/explain.py` (RAG explanation writer) and `ingestion/search.py`
(hybrid/vector/keyword retrieval) rather than reimplementing them, and adds a
Postgres-backed cache plus per-request latency/token/cost logging in the same
Supabase database ingestion already uses.

## Setup

This reuses the `ingestion/` virtual environment (it already has psycopg,
sentence-transformers, google-genai, etc. — a second venv would mean
re-downloading sentence-transformers/torch, which is a large, this-network's-been-
unreliable-tonight download). From the repo root:

```bash
cd ingestion
.venv\Scripts\pip install -r ..\backend\requirements.txt   # adds fastapi/uvicorn/pytest on top
cd ..\backend
..\ingestion\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

Secrets: `DATABASE_URL` and `GEMINI_API_KEY` are read from `ingestion/.env` (not
duplicated here). Optional, for `/email-checklist` to actually send mail:
`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` as environment variables —
without them it responds `{"sent": false, "error": "SMTP not configured"}` rather
than crashing.

## Try it

```bash
curl -X POST http://localhost:8000/explain -H "Content-Type: application/json" -d "{\"portal\": \"hec_attestation\", \"lang\": \"en\", \"fields\": [{\"label\": \"What is the maximum size for the profile picture?\"}]}"
curl http://localhost:8000/checklist/hec_attestation
curl http://localhost:8000/rules/hec_attestation
```
Interactive docs at `http://localhost:8000/docs` once the server is running.

## Tests

```bash
cd backend
..\ingestion\.venv\Scripts\python.exe -m pytest -v tests/test_api.py
```
These hit the real Supabase DB and make real Gemini calls (same credentials
ingestion/.env already has) — no mocking, so expect each explain test to take
several seconds to tens of seconds depending on cache hits and this network's
current latency. They are NOT run against a FastAPI TestClient's in-process
transport fakery; they go through the real app with real I/O.

## Status

| Endpoint | Status |
|---|---|
| `POST /explain` | Working: confidence-gated retrieval, citation-validated LLM answer, English+Urdu, cached in Postgres, logged with latency/tokens/approx cost |
| `GET /checklist/{portal}` | Working, one portal (`hec_attestation`) hardcoded from the ingested Documents Required text (see `app/checklist.py`'s docstring for why it's hardcoded rather than parsed at request time) |
| `GET /rules/{portal}` | Working, but returns `[]` until `rules/approved_rules.json` exists — that file is the rule-compiler component's output, built separately |
| `POST /email-checklist` | Working against real SMTP if `SMTP_*` env vars are set; otherwise returns a clean `sent: false` rather than erroring |
| `POST /match-field` | Working: exact-match + embedding-similarity label-to-field matcher (`app/matcher.py`). Measured accuracy 62%, macro-F1 0.58 on a 50-label hand-written test set (`evaluation/matcher_test_set.json` / `evaluate_matcher.py`) — honest, not great: see design notes below |

## Design notes / things the team should know

- **Cache + logging schema** (`app/cache.py`): two new tables in the same Supabase
  DB, `explain_cache` (portal, field_label, lang) -> explanation, and
  `explain_logs` (one row per request — cached or not, status, latency,
  tokens, approx cost). Both are created automatically on first request
  (`ensure_schema`), no manual migration needed.
- **Token/cost capture** (`app/metrics.py`): `ingestion/explain.py` doesn't expose
  token usage from its internal Gemini call, and per the brief this component
  must not modify files outside `backend/`. Instead `metrics.install_patch()`
  swaps `explain._call_gemini` for an equivalent that also records
  `response.usage_metadata`, thread-local so concurrent requests don't
  cross-contaminate counters. **`approx_cost_usd` is a placeholder estimate** —
  `gemini-3.1-flash-lite` pricing wasn't published in a form I could find while
  building this; the two `APPROX_USD_PER_1K_*_TOKENS` constants at the top of
  `metrics.py` are the only place to correct once real pricing is known.
- **One DB connection per request** (`_get_conn`/`conn.close()` in `main.py`):
  simplest correct thing at this request volume; a connection pool
  (`psycopg_pool`) would be the first thing to add before any real deployment
  load.
- **`explain_field()` always computes both languages** in one call regardless of
  the requested `lang` (see `ingestion/explain.py`), so `/explain` caches both
  `en` and `ur` rows from a single cache-miss call — a later request for the
  *other* language is then also a cache hit, not a second LLM round trip.
- **`GET /rules/{portal}` shape — fixed.** The rule compiler's actual output
  (`rules/approved_rules.json`) is a single-portal `{"portal": ..., "rules": [...]}`
  object; `get_rules` originally only handled a flat list or a `{portal: [...]}`
  dict and silently returned `[]` against the real file. Fixed in `main.py`, with
  a test (`test_rules_returns_the_real_approved_rules`) that asserts a non-empty
  result rather than just "a list", so this can't regress silently again.
- **Label-to-field matcher** (`app/matcher.py`): exact normalized-string match
  first (instant, no model call), then `multilingual-e5-small` cosine similarity
  (same model `ingestion/search.py` already loads — no second model). No
  training, per the team's simplified plan. `MATCH_THRESHOLD = 0.85` was
  calibrated by sweeping against the 50-label test set (not guessed) — see
  `evaluate_matcher.py`'s threshold-sweep output. Embeddings use a **symmetric**
  `"query: "` prefix on both the input label and the canonical field labels,
  which measured slightly better here (38/50 vs 36/50 top-1 matches) than the
  usual asymmetric query/passage convention, since both sides are short form
  labels rather than a query-and-document pair. **Known limitation:** two fields
  share the literal label "Country" (`country`, `degree_country` — different
  tabs); the matcher has no section/tab context to disambiguate them yet.
  **Honest result:** 62% accuracy / macro-F1 0.58 on paraphrased and Urdu
  labels — well short of a trained classifier's likely performance, but with
  zero training data or GPU time required; flagged for Assignment 4 if a bigger
  embedding model (once reliably downloadable) doesn't close the gap on its own.
- **Not yet done:** connection pooling, auth/rate-limiting (none exists — fine
  for a class demo, not for a public deploy).
