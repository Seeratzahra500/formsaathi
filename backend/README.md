# FormSaathi backend

FastAPI service implementing the API in `../CONTRACT.md`: `POST /explain`,
`GET /rules/{portal}`, `GET /checklist/{portal}`, `POST /email-checklist`.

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
- **Not yet done:** connection pooling, auth/rate-limiting (none exists — fine
  for a class demo, not for a public deploy), and the `GET /rules/{portal}`
  response currently expects `rules/approved_rules.json` to be either a flat
  list or a `{portal: [...]}` dict — confirm which shape the rule-compiler
  component actually writes and adjust `main.py:get_rules` if it differs.
