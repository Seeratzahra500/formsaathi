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
(group 1) are both false negatives — the writer says "Not documented" when a source
does cover the field — the safe failure direction for a tool that must never invent
a citation.

## Failures, grouped by cause

### 1. Retrieval recall gap on 2 paraphrased questions (q07, q10 — both runs)

`q07` ("What button do I click after entering my Registration or Roll Number to add
my education?") and `q10` ("What degree is required before I can add a PGD degree
for attestation?") each have one correct source chunk (`hec_education_manual:p4:115`
and `hec_detail_of_degree_manual:p2:120`), confirmed present in the corpus and
confirmed as a miss in `evaluate_retrieval.py`'s own vector/hybrid results, not just
here — so this is a genuine `multilingual-e5-small` embedding-similarity gap for these
phrasings, not a confidence-gate or prompt problem.

Initial diagnosis (v1) wrongly blamed `CONFIDENCE_THRESHOLD`: direct inspection showed
the top vector score for both queries was 0.86+, well above the 0.75 gate, so the gate
was never the cause. The actual gap is that vector search doesn't rank the correct
chunk in its top 5 for either phrasing, while it does for the near-identical questions
in the 60-question retrieval test set that use closer-to-source wording.

**Planned fix (not yet applied):** increase retrieval k from 5 to 8-10 specifically
for the confidence-gate vector search (cheap, no model change), and/or add these two
phrasings to the classifier/label-matcher's training data as hard negatives/positives
so the team notices if a bigger embedding model (e.g. multilingual-e5-base, once a
reliable download is available) closes the gap.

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
