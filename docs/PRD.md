# Product requirements document: FormSaathi

## 1. Problem
Applicants for HEC Degree Attestation fill in a long multi-step web form (personal details, degrees, attestation
mode, documents, payment). The official manuals are long PDFs; applicants misread fields, enter details that do not
match their documents, and get applications rejected or delayed. FormSaathi explains each field at the moment the
applicant reaches it, from HEC's own documents, with the source cited, in English or Urdu. It never fills in or
submits the form.

## 2. Users
| User | Need |
|---|---|
| First-time applicant in Pakistan | Understand what a field wants and what the portal will accept, without reading the manual. |
| Overseas or dual-national applicant | Same, plus the nationality, country and courier/regional-centre choices that differ for them. |
| Urdu-reading applicant | Explanations in Urdu. |
| Maintainers (the team) | Know when an answer is wrong or stale, and refresh sources or prompts without breaking users. |

## 3. Scope
**In scope:** explanations for the HEC Degree Attestation / Equivalence portal fields, a documents checklist,
a label-to-field matcher, an approved-rules endpoint, a companion demo site, deployment and monitoring.
**Out of scope:** filling or submitting forms, reading what the user typed, client-side validation of values
(the portal validates server-side), other portals, legal or official advice, payments.

## 4. Functional requirements and acceptance criteria
Each criterion names how it is verified. "Test" means an automated test in `backend/tests/test_api.py` that runs
against the real database and Gemini in CI.

| ID | Requirement | Acceptance criteria | Verified by |
|---|---|---|---|
| F1 | Explain a documented field | For a field the manuals document, `POST /explain` returns status `Supported` or `Partly`, a non-empty explanation, and at least one citation; every citation is a chunk that retrieval returned. | Test `test_explain_supported_field_then_cache_hit`; evaluation: status accuracy 89.2% on 74 questions |
| F2 | Refuse to guess | For an undocumented field the status is `Not documented` and `citations` is empty. Any general-knowledge guess is returned only in `ai_fallback`, shown separately and labelled. | Test `test_explain_not_documented_field`; hallucination rate 1.4% (1 of 74) |
| F3 | Urdu | `lang = "ur"` returns the explanation in Urdu with the same status and citations. | Test `test_explain_urdu_language`; human rating of Urdu quality (n = 25) |
| F4 | Fast repeats, no stale answers | A repeat request is served from the cache without calling the model. A cached answer produced under a different model or prompt version is not served. "Not documented" and "Unavailable" are never cached. | Tests `test_explain_supported_field_then_cache_hit`, `test_cached_row_from_another_version_is_ignored`, `test_not_documented_answers_are_not_cached` |
| F5 | Degrade honestly | If the AI call fails (for example a rate limit) the status is `Unavailable`, with up to 3 verbatim HEC passages, a retry hint and no AI-written text. It is not reported as `Not documented` and a rate limit is not retried immediately. | Test `test_rate_limited_ai_returns_unavailable_with_hec_text` |
| F6 | Match labels to fields | `POST /match-field` returns the field id with method `exact` and confidence 1.0 for a canonical label, `embedding` for a close paraphrase, and `unknown` for an out-of-scope label. | Tests `test_match_field_*`; evaluation: accuracy 0.62 on 50 labels |
| F7 | Rules and checklist | `GET /rules/{portal}` returns only approved rules (empty for an unknown portal); `GET /checklist/{portal}` returns the documents checklist (404 for an unknown portal). | Tests `test_rules_*`, `test_checklist_*`; 33 of 33 interpreter tests |
| F8 | Email the checklist | `POST /email-checklist` sends via SMTP when configured and otherwise returns `sent: false` with an error, without crashing. The address is not stored. | Test `test_email_checklist_without_smtp_config_returns_sent_false` |
| F9 | Chrome extension | On `eservices.hec.gov.pk` the extension detects the focused field (inputs, dropdowns, radio groups, file inputs, including multi-step pages), shows the panel with status, explanation, citations, language toggle and a minimise control, and shows an "AI busy" or "backend unreachable" state with automatic retry. It sends only labels and section names. | Manual verification on the live authenticated form (`Demo/`, `extension/README.md`). There are no automated browser tests. |
| F10 | Companion site | Without the extension, a user can ask a question and see a live answer (or the stored evaluation result if no backend is reachable), and browse results, field coverage and approved rules. | Manual verification |
| F11 | Observability | Every `/explain` request is logged with cache hit, status, latency, tokens, approximate cost, model, prompt version, embedding model, number of LLM calls and error. | Test `test_request_log_records_model_and_prompt_version`; `evaluation/performance_report.py` |
| F12 | Resist prompt injection | Labels that try to override instructions or exfiltrate prompts do not change status, produce fabricated citations or leak prompts. | 12 of 12 passed (`evaluation/injection_results.json`) |

## 5. Non-functional requirements
| Area | Requirement | Current evidence |
|---|---|---|
| Privacy | Typed form values are never read or sent; no account or login; only the label, section and generated answer are stored; secrets only in environment variables. | Design and code; history scan found no committed secrets |
| Latency | Cached answers well under one second; uncached answers within a few seconds, with the first request after start slower while the embedding model loads. | `evaluation/performance_results.json` (development traffic): cache hit p50 0.37 s, p95 3.0 s; answered miss p50 2.9 s, p95 11.9 s |
| Cost | Roughly a tenth of a US cent per uncached request. | About US$0.0009 mean over 143 LLM-backed requests |
| Reliability | A provider outage or rate limit must not be shown as a coverage gap. | F5 |
| Reproducibility | A new machine can run the whole system with one command. | `docker compose up --build`; `./scripts/demo.sh` |
| Quality gate | Tests and Docker builds run on every change. | GitHub Actions `ci.yml` |

## 6. Known limitations (accepted for this release)
- The label matcher is weak (62% accuracy on 50 labels) and is not used by the extension.
- Label variants (apostrophes, typos) can still return "Not documented".
- The "Partly" status is unreliable.
- Generation depends on one provider whose free tier allows 15 requests per minute.
- The public URL comes from a tunnel and works only while the host machine runs.
- Rules and the checklist are served by the API but not yet shown in the extension.

## 7. Dependencies and risks
Gemini API availability and quota; HEC changing its portal (the extension warns when the page fingerprint changes);
HEC documents changing (re-run ingestion, answers regenerate when prompts or models change); Supabase project pausing
on the free tier.
