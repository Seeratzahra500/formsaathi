# API documentation

Machine-readable spec: [`openapi.json`](openapi.json) (OpenAPI 3, exported from the running app). Interactive docs
are served by the backend at `/docs` (Swagger UI) and `/redoc`. The behavioural contract is in
[`../CONTRACT.md`](../CONTRACT.md). Base URL: `http://localhost:8000` locally, or the tunnel URL printed by
`./scripts/demo.sh`. No authentication; CORS allows the origins in `CORS_ORIGINS`.

| Method and path | Purpose |
|---|---|
| `POST /explain` | Grounded explanation of one or more form fields, English or Urdu |
| `POST /match-field` | Map an on-page label to one of the 42 known field ids |
| `GET /rules/{portal}` | Approved validation rules for a portal |
| `GET /checklist/{portal}` | Documents checklist for a portal |
| `POST /email-checklist` | Email the checklist (needs SMTP settings) |

## `POST /explain`
Request:
```json
{"portal": "hec_attestation", "lang": "en",
 "fields": [{"label": "Profile Picture", "section": "Personal Info"}]}
```
`lang` is `"en"` (default) or `"ur"`. `section` is optional. Typed values are never part of the request.

Response (one result per field, same order):
```json
{"results": [{
  "label": "Profile Picture",
  "explanation": "You must upload a formal photograph for your profile. The file must be in PNG or JPG format and cannot exceed a size of 15 MB.",
  "example": "photo.jpg",
  "status": "Supported",
  "citations": ["hec_portal_field_scan:p1:168", "hec_portal_manual:p63:310", "hec_profile_manual:p1:100"],
  "cached": true,
  "latency_ms": 430.9,
  "ai_fallback": null,
  "passages": null,
  "retry_after_s": null
}]}
```
| `status` | Meaning | Other fields |
|---|---|---|
| `Supported` | The documents state it. | `citations` non-empty |
| `Partly` | The documents cover only part of it. | `citations` non-empty |
| `Not documented` | Retrieval was not confident, or the model found no support. | `citations` empty; `ai_fallback` may hold `{explanation, example}`, an ungrounded guess that clients must show separately and label |
| `Unavailable` | The AI call failed (for example a rate limit). Says nothing about coverage. | `passages` holds up to 3 `{chunk_id, page, text}` verbatim excerpts; `retry_after_s` says when to retry; never cached |

Errors: `422` for a malformed body; `500` if the database is unreachable.

## `POST /match-field`
```json
{"label": "Upload your photo"}  ->  {"field_id": "profile_picture", "confidence": 0.91, "method": "embedding"}
```
`method` is `exact`, `embedding` or `unknown` (`field_id` is `null` for `unknown`).

## `GET /rules/{portal}`
```json
{"portal": "hec_attestation", "rules": [{"field": "profile_picture", "type": "length", "value": {"unit": "MB", "max": 15}, "source": "hec_profile_manual:p1:100"}]}
```
`type` is one of `required`, `pattern`, `length`, `allowed_values`, `date_range`, `cross_field_equality`,
`conditional_required`. Unknown portals return an empty list.

## `GET /checklist/{portal}`
`{"portal": "hec_attestation", "items": [{"id": "cnic_or_passport", "label": "...", "required": true}]}`. Unknown portals return `404`.

## `POST /email-checklist`
`{"portal": "hec_attestation", "email": "user@example.com"}` returns `{"sent": true}` or `{"sent": false, "error": "SMTP not configured"}`. The address is not stored.

## Example calls
```bash
curl -s -X POST http://localhost:8000/explain -H 'Content-Type: application/json' \
  -d '{"portal":"hec_attestation","lang":"en","fields":[{"label":"Father Name","section":"Personal Info"}]}'
curl -s http://localhost:8000/rules/hec_attestation
curl -s -X POST http://localhost:8000/match-field -H 'Content-Type: application/json' -d '{"label":"Profile Picture"}'
```
