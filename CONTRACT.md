# FormSaathi — cross-component contract

Single source of truth for the API shapes and file formats every component builds
against, so backend/extension/rules/companion can be built in parallel without
waiting on each other. Update this file first if a shape needs to change, then the
component.

## Backend API (FastAPI, `backend/`)

Base URL in dev: `http://localhost:8000`. All JSON in, JSON out.

### `POST /explain`
Request:
```json
{
  "portal": "hec_attestation",
  "lang": "en",
  "fields": [
    {"label": "Profile Picture", "section": "Personal Info"},
    {"label": "Title", "section": "Personal Info"}
  ]
}
```
Response: one entry per input field, same order:
```json
{
  "results": [
    {
      "label": "Profile Picture",
      "explanation": "...",
      "example": "...",
      "status": "Supported",
      "citations": ["hec_profile_manual:p1:100"],
      "cached": false,
      "latency_ms": 812.3
    }
  ]
}
```
`lang: "ur"` returns `explanation`/`example` in Urdu (same `status`/`citations`).
Internally this wraps `ingestion/explain.py:explain_field` per field, with a cache
keyed on `(portal, field_label, lang)` — a hit must skip the model call entirely
(rubric D5 wants cached vs. uncached latency reported separately).

### `GET /rules/{portal}`
Returns only **approved** rules (see Rule format below):
```json
{"portal": "hec_attestation", "rules": [ {"field": "cnic", "type": "pattern", "value": "^[0-9]{13}$", "source": "manual p.5"} ]}
```

### `GET /checklist/{portal}`
```json
{"portal": "hec_attestation", "items": [{"id": "cnic_copy", "label": "Copy of valid CNIC or Passport", "required": true}]}
```

### `POST /email-checklist`
Request: `{"portal": "hec_attestation", "email": "user@example.com"}`. Sends the
checklist via SMTP; the address is never stored (per the plan's privacy rule).
Response: `{"sent": true}` or `{"sent": false, "error": "..."}`.

## Rule format (`rules/`)

One JSON object per rule, matching Tab1's own example exactly:
```json
{"field": "cnic", "type": "pattern", "value": "^[0-9]{13}$", "source": "manual p.5"}
```
`type` is one of: `required`, `pattern`, `length`, `allowed_values`, `date_range`,
`cross_field_equality`, `conditional_required`. Draft rules (LLM output, not yet
reviewed) live in `rules/draft_rules.json`; a human-approved subset is copied to
`rules/approved_rules.json`, which is the only file `GET /rules/{portal}` serves.

## Field input shape (extension -> backend)

The extension sends **labels and structure only, never typed values**:
`{"label": "<on-page text, * stripped>", "section": "<nearest heading>"}`. This
matches `field_records.json`'s `label`/`section`/`tab` columns (`tab` maps to
`section` here) — the extension can reuse `evaluation/field_records.json` as its
local fallback/dictionary if the backend is unreachable.

## Who owns what (unchanged from README.md)

| Folder | Built by |
|---|---|
| `ingestion/` | done (this session) — download/extract/chunk/embed, `search.py`, `explain.py` |
| `evaluation/` | done (this session) — test sets, eval scripts, dashboard |
| `backend/` | this session, in parallel |
| `rules/` | this session, in parallel |
| `extension/` | this session, in parallel |
| `companion/` | this session, in parallel |

Each component: write files only in your own folder (plus this CONTRACT.md if a
shape genuinely needs to change). Do not run `git add`/`commit`/`push` — commits are
handled centrally after all parts are collected, to avoid concurrent-write races on
the same repo.
