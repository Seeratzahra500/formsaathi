# Explanation writer: error analysis

From the first full run of `evaluate_explanations.py` against the 48-question
`explanation_test_set.json` (38 Supported + 10 Not-documented items), rubric D4.
Raw data: `explanation_results.json`. Re-run after any fix below to confirm it closes
the gap — these numbers are reproducible from the repo scripts (no manual editing).

## Summary

| | RAG (hybrid retrieval + confidence gate) | No-retrieval baseline (same LLM) |
|---|---|---|
| Status accuracy | 85.4% (41/48) | 70.8% (34/48) |
| Hallucination rate (on the 10 Not-documented items) | 50% (5/10) | 80% (8/10) |
| Citation precision (mean, Supported items) | 72.7% | n/a |

RAG substantially reduces hallucination versus the no-retrieval baseline (50% vs
80% on fields the sources don't cover) and raises status accuracy by ~15 points,
but doesn't eliminate hallucination — see group 2 below.

## Failures, grouped by cause

### 1. Confidence gate too strict on paraphrased questions (2 failures: q10, q37)

`q10` ("What degree is required before I can add a PGD degree for attestation?")
and `q37` ("How should I enter my passport number in the online application?")
both have a correct source chunk (confirmed in the retrieval evaluation), but the
e5-small cosine similarity between the paraphrased question and that chunk fell
just under `CONFIDENCE_THRESHOLD = 0.75` in `ingestion/explain.py`, so the writer
returned "Not documented" without ever calling the LLM.

**Planned fix:** lower the threshold (try 0.70) and re-run; if that raises false
positives elsewhere, make the gate adaptive — e.g. also accept the top keyword-search
score as a second, independent signal (this is exactly what `hybrid_search` already
computes, so the gate should use both scores it already has instead of vector score
alone).

### 2. Hallucination on dropdown/validation questions with weak evidence (5 failures: nd02, nd04, nd05, nd06, nd08)

All five are questions about *validation rules or dropdown option lists*
(Father Name validation, City, District, Postal Code, Address format) where the
retrieved chunks only **name** the field (mostly from our own field-scan notes,
e.g. `hec_portal_field_scan:p1:164`) without stating the rule or options asked
about. The model treated "the field is mentioned" as enough evidence to answer
"Supported" or "Partly" instead of recognising that *the specific thing asked*
(a validation rule, an option list) is absent.

**Planned fix:** tighten `SYSTEM_PROMPT` in `ingestion/explain.py` with an explicit
rule: *"Partly"/"Supported" requires the passages to state the specific fact asked
for (a rule, a limit, an option list) — merely naming the field is "Not documented."*
Re-run `evaluate_explanations.py` after the prompt change; this is a pure prompt
fix, no retrieval change needed.

### 3. No-retrieval baseline hallucinates almost every unsupported field (8 of 10 Not-documented items)

Without any passages, the same model answers confidently and plausibly for
Middle Name, Father Name, Country/City/District dropdowns, Degree Obtained By,
Address format and Discipline — all fields HEC's own sources do not explain. This
is the expected failure mode for an ungrounded LLM and is the main argument for
keeping retrieval + the confidence gate in the product rather than using the LLM
to answer field questions directly (rubric B5/D3 technical-alternatives story).

### 4. Occasional API errors under rate limiting (3 baseline calls: q36, q38, nd06)

Three of the 96 live Gemini calls in this run returned an error (visible as
`predicted_status: "error"` in `explanation_results.json`), most likely transient
rate-limiting from running 96 calls back to back on a free-tier key.

**Planned fix:** add one retry with backoff specifically for the no-retrieval
baseline helper (the main `explain_field` path already retries once); track the
real failure/fallback rate per rubric D5 rather than silently treating an error
as "Not documented."

## Not yet covered

This run only has 10 "Not documented" examples and all 38 "Supported" examples
came from the retrieval test set (no "Partly" ground truth yet). Before the final
evaluation, add: (a) more "Partly" examples (fields that are named but only
half-explained), and (b) grow past 48 toward the 60+ the plan calls for, per
field in `field_records.json` not yet covered by either test set.
