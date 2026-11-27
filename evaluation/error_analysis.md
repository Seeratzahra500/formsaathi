# Explanation writer: error analysis

Two runs of `evaluate_explanations.py` against the 48-question
`explanation_test_set.json` (38 Supported + 10 Not-documented items), rubric D4.
Raw data: `explanation_results.json` (latest run). Both runs are reproducible from
the repo scripts (no manual editing) — re-run with `git stash` on `ingestion/explain.py`
to reproduce the "before" numbers if needed.

## Before / after the fixes below

| | v1 (original) | v2 (after both fixes) | no-retrieval baseline (v2) |
|---|---|---|---|
| Status accuracy | 85.4% (41/48) | **95.8% (46/48)** | 64.6% (31/48) |
| Hallucination rate (10 Not-documented items) | 50% (5/10) | **0% (0/10)** | 16.7% |
| Citation precision (mean, Supported items) | 72.7% | 70.8% | n/a |

The prompt fix (group 2 below) eliminated every hallucination on the Not-documented
set without needing any threshold or retrieval change. The two remaining misses
(groups 1a, 1b) are both false negatives — the writer says "Not documented" when a
source does cover the field — the safe failure direction for a tool that must never
invent a citation, and only one of the two (1a) is a real, reproducible gap.

## Failures, grouped by cause

### 1a. Genuine retrieval recall gap (q10)

`q10` ("What degree is required before I can add a PGD degree for attestation?") has
one correct source chunk, `hec_detail_of_degree_manual:p2:120`, confirmed present in
the corpus — but direct inspection of `vector_search`'s top 5 for this exact phrasing
shows the correct chunk does not appear at all (top hit is a different, unrelated
chunk at 0.87). `q10` is also a confirmed miss in `evaluate_retrieval.py`'s own
vector and hybrid results, not just here, so this is a genuine `multilingual-e5-small`
embedding-similarity gap for this phrasing, independent of the explanation writer.
The confidence gate itself is not the cause: the top vector score (0.87) is well
above `CONFIDENCE_THRESHOLD = 0.75` — the gate passes, the LLM is called, and it
correctly reports "Not documented" given the (wrong) chunks it was handed.

**Planned fix (not yet applied):** increase retrieval k from 5 to 8-10, and/or add
this phrasing to the classifier/label-matcher's training data as a hard example so
the team notices if a bigger embedding model (e.g. multilingual-e5-base, once a
reliable download is available) closes the gap.

### 1b. LLM sampling variance, not a retrieval or prompt bug (q07)

`q07` ("What button do I click after entering my Registration or Roll Number to add
my education?") looked at first like the same kind of failure, but checking directly
showed the correct chunk (`hec_education_manual:p4:115`, which explicitly says "Click
Add Education button") is retrieved as the **top** result (score 0.8843) and was never
a retrieval miss in `evaluate_retrieval.py` either. Re-running `explain_field` on this
exact question outside the suite returned "Supported" with the correct citation on the
very next call — so the one miss in the full-suite run was the LLM occasionally
answering "Not documented" on a single sampling, not a reproducible defect. Worth
noting as a measured failure rate (roughly 1/48 ≈ 2% in this run) rather than a bug to
fix in code; a second automatic retry (already present for a *failed* call, see group 4)
could be extended to also retry once on an unexpected "Not documented" when the
confidence gate was confidently passed, if this recurs in later runs.

### 2. [FIXED] Hallucination on dropdown/validation questions with weak evidence

v1 had 5 hallucinations (nd02, nd04, nd05, nd06, nd08) — all questions about
*validation rules or dropdown option lists* (Father Name validation, City, District,
Postal Code, Address format) where the retrieved chunks only **named** the field
(often from our own field-scan notes) without stating the rule or options asked
about. The model treated "the field is mentioned" as enough evidence to answer
"Supported" or "Partly".

**Fix applied:** tightened `SYSTEM_PROMPT` in `ingestion/explain.py` with an explicit
rule — naming a field is not evidence; "Supported"/"Partly" require a passage to
state the *specific fact asked for*. Re-running the full suite confirmed all 10
Not-documented items, including all 5 that previously hallucinated, now correctly
return "Not documented" with no citations.

### 3. No-retrieval baseline hallucinates most unsupported fields (5-8 of 10, across both runs)

Without any passages, the same model answers confidently and plausibly for Middle
Name, Father Name, Country/City/District dropdowns, Degree Obtained By, Address
format and Discipline — all fields HEC's own sources do not explain. This is the
expected failure mode for an ungrounded LLM and is the main argument for keeping
retrieval + the confidence gate in the product rather than letting the LLM answer
field questions directly (rubric B5/D3 technical-alternatives story).

### 4. Occasional API errors under rate limiting

A handful of the ~192 live Gemini calls across both runs returned a transient error
(free-tier rate limiting from back-to-back calls), silently counted as a baseline
miss rather than retried.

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
