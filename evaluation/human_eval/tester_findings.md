# Tester findings: pilot sessions on the live HEC portal (6 Dec 2026)

Two team members used the unpacked extension on `eservices.hec.gov.pk` against a backend exposed through
`scripts/demo.sh`. Both hit the same problems. This file records what they saw, the verified cause, the fix, and
the state afterwards. These are **qualitative incident findings**; the scored ratings and agreement figures for
rubric D6 come from the rating sheets (see `PROTOCOL.md`).

Evidence for each cause is in `explain_logs` / `explain_cache` (latency, `cached` flag, status, model and prompt
version) and the backend container log. "Reported" means stated by the testers and not yet re-measured.

## AI-quality findings

### F1. Wrong "Not documented" for a documented field (stale cache)
- **Seen by both testers:** on the HEC sign-in page, the `CNIC/Passport/POC` field showed *Not documented*.
- **Expected:** *Supported*. The portal manual (p7, "Sign In" step) documents this field.
- **Cause (verified):** the answer was a cache row written on 28 Nov by an older version of the system and then
  served on every request (`cached = true`, about 0.3 s, no tokens). Retrieval was fine: the top match was
  `hec_portal_manual:p7:187` at cosine 0.892, well above the 0.75 gate. A fresh run returned *Supported* with the
  correct explanation and citations.
- **Scale of the problem (audit of the cache):** 55 English rows, 43 dated 28 Nov; 19 were *Not documented*,
  including real form fields (Postal Code, Marital Status, Middle Name, Gender, Registration/Roll Number, Total
  Marks, Obtained Marks).
- **Fix:** PR #6 (`fix/cache-versioning`). Cached rows carry the model and prompt version and are ignored on a
  mismatch, so all old rows regenerate on demand; *Not documented* is no longer cached.
- **After:** reported fixed by the testers; the sample in `sample.json` re-checks it.
- **Category:** stale-cache error. **Severity:** high (wrong status shown to the user).

### F2. "Not documented" on Father Name, Country, District and City (AI rate limit shown as a coverage gap)
- **Seen by both testers:** these four dropdown/input fields showed *Not documented* although the manuals cover
  them.
- **Cause (verified):** Gemini returned `429 RESOURCE_EXHAUSTED` (free tier, limit 15 requests per minute for
  `gemini-3.1-flash-lite`, "retry in 26 s"). The answers had to be regenerated after the cache change, the
  extension requests every field on the page at once and each uncached field costs 2-3 Gemini calls, and CI and
  development share the same key. At 15:20 UTC the same four labels were *Supported*/*Partly* from the cache;
  at 15:44 UTC they were regenerated in about 1.5-1.7 s (far too fast for a real answer) with 429s for both
  attempts and the fallback call in the backend log. Retrieval scored 0.84-0.86 for all four, and fresh isolated
  runs gave *Supported* (*Partly* for City).
- **Defect behind it:** a failed AI call was reported as *Not documented*, which is false. The pipeline also
  retried a rate limit immediately.
- **Fix:** PR #7 (`feat/ai-busy-fallback`). A failed AI call returns *Unavailable* with the verbatim HEC passages
  and an "AI is busy" notice, is not cached, and a 429 is not retried at once. The extension retries after the
  suggested delay.
- **After:** reported by the testers as mostly working. A burst can still hit the free-tier limit; the planned
  mitigation is cache pre-warming for the 42 known fields and a separate key for CI.
- **Category:** provider rate limit mislabelled as a coverage gap. **Severity:** high.

### F7. Label variants miss: `Father's Name` and the typo `Midlde Name` (confirmed, not a rate limit)
- **Seen in the sample run (E07, E32):** both came back *Not documented* with no AI-busy retries, so the provider
  was available. `Father's Name` reached the model with relevant passages (retrieval 0.847 against the 0.75 gate)
  and was still declined; the exact label `Father Name` is *Supported* (E36).
- **Cause:** the grounded model is strict about label wording, and retrieval does not normalise labels
  (apostrophes, typos, case).
- **Status:** open. Candidate fixes: normalise labels before retrieval and caching, and map the extension's
  detected label to the canonical field with the existing label matcher (`/match-field`). The raters judge these
  two items in the rating sample.

## Product and infrastructure issues found in the same sessions
| # | Symptom | Cause | Fix |
|---|---|---|---|
| F3 | Panel said "could not reach the backend" with a correct tunnel URL | Extension `host_permissions` did not include `*.trycloudflare.com`, so the background worker's request was blocked | PR #5 |
| F4 | Companion site: "(no cached question list found)" | The nginx image shipped only 4 files; the site reads `../evaluation` and `../rules` | `fdd89cd` (PR #3) |
| F5 | Companion site: "No live backend reachable" | 4 s request timeout versus a 12-16 s cold first request | `2860f42` (PR #3), now 45 s |
| F6 | Tunnel URL detected wrongly, 405 on every check | The script matched Cloudflare's own `api.trycloudflare.com` in the logs | `c23a307` (PR #3) |

## What the sessions show
- The retrieval layer behaved correctly in every incident (right passages, scores above the gate). The visible
  errors came from stale cached answers and from AI-call failures being reported as "not documented".
- Both are failure-handling defects, not knowledge gaps, and both are now covered by automated tests
  (`test_cached_row_from_another_version_is_ignored`, `test_rate_limited_ai_returns_unavailable_with_hec_text`).
