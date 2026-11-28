# Explanation writer: error analysis

Three runs of `evaluate_explanations.py`, growing from the original 48-question
`explanation_test_set.json` (38 Supported + 10 Not-documented) to 74 (62 Supported +
10 Not-documented + 2 Partly), rubric D4. Raw data: `explanation_results.json`
(latest run). All runs are reproducible from the repo scripts (no manual editing).

## Before / after, and at scale

| | v1 (48 q) | v2 (48 q, after both fixes) | v3 (74 q, grown set) | no-retrieval baseline (v3) |
|---|---|---|---|---|
| Status accuracy | 85.4% (41/48) | 95.8% (46/48) | **89.2% (66/74)** | 70.3% |
| Hallucination rate (Not-documented items) | 50% (5/10) | 0% (0/10) | **1.4% (1/74 overall)** | 10.8% |
| Citation precision (mean, Supported items) | 72.7% | 70.8% | 65.3% | n/a |

The prompt fix (group 2 below) eliminated hallucination on the original 10
Not-documented items; growing the test set to 74 questions (24 more Supported
questions spanning more of the manuals/FAQs, plus 2 new Partly cases) surfaced one
fresh hallucination (nd06, a case the smaller set never exercised) and 7 total
misses — accuracy at scale (89.2%) is realistically a bit below the small-set
number (95.8%), as expected: a bigger, more varied test set finds more real edge
cases rather than the model getting worse. Every miss except nd06 is a false
negative (the safe direction).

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

### 5. [NEW at 74 questions] A fresh hallucination the smaller set never exercised (nd06)

`nd06` ("Is the Postal Code field required in Mailing Address?") came back
"Partly" with a citation, when the sources genuinely don't state the requirement
(`field_records.json` itself marks Postal Code's required status as "to confirm").
This is the same failure *shape* as group 2 (treating a nearby mention as partial
evidence) resurfacing on a question the original 10-item Not-documented set didn't
include — exactly why growing the test set matters: a model fix measured as 100%
on 10 examples was never going to be 100% on 74.

**Planned fix:** the same prompt rule from group 2 should in principle cover this
case; worth adding 5-10 more Postal-Code-shaped adversarial questions (ones about a
field whose manual coverage is itself ambiguous/partial, not just absent) to see if
this is a one-off or a real gap in the current prompt wording.

### 6. The system never produces "Partly" in practice (p01, p02)

Both new, genuinely-grounded "Partly" test cases (Title dropdown options; Mode of
Study options — in each case the manual names the field/requirement but never
lists the specific options) came back "Not documented", not "Partly". Combined with
group 5 (a rare case going the *other* way, "Not documented" material coming back
"Partly"), the evidence so far is that the model treats "Partly" inconsistently
rather than reliably reserving it for partial-coverage cases — likely because
group 2's prompt fix, which deliberately narrowed what counts as "Supported"/"Partly"
evidence to stop hallucination, pushed the model toward the safe "Not documented"
default more often than intended for genuinely partial cases.

**Fix attempted and reverted.** Added a worked example of a correct "Partly" case
to `SYSTEM_PROMPT` (a passage giving a concrete instruction about the field, e.g.
"select the appropriate title from the dropdown", should be "Partly" even without
the specific detail asked for). Re-ran the full 74-question suite to check it:

| | before this attempt | after this attempt |
|---|---|---|
| p01 (Title) | Not documented (miss) | **Partly (fixed)** |
| p02 (Mode of Study) | Not documented (miss, genuine retrieval gap — unaffected either way) | Not documented (miss, unchanged) |
| Hallucination rate (overall) | 1.4% (1/74) | **8.1% (6/74)** |

p01 was fixed, but the same wording made the model over-apply "Partly" to five
previously-correct Not-documented items (nd02, nd04, nd05, nd06, nd07, nd09) —
a 6x increase in hallucination for a 1-question gain, a bad trade for a tool
where a false "Not documented" is safe and a false "Partly"/"Supported" is not.
**Reverted** to the original prompt rather than keep a change that made the
dominant failure mode (hallucination) five times more common. The original
prompt's SYSTEM_PROMPT is unchanged in the repo; this attempt never got
committed. Group 6's underlying issue (the model doesn't reserve "Partly"
consistently) is real and still open, but the fix needs to be narrower than a
general instructions-count-as-evidence rule — e.g. a worked example paired with
an explicit *counter*-example of what still isn't enough, rather than loosening
the rule across the board.

## Not yet covered

Both test sets are now past the plan's 60+ target (retrieval: 62, explanation: 74).
Remaining gaps: more "Partly" ground truth beyond the 2 added here, and a real
(not reverted) fix for groups 5-6 — the evaluation harness itself did its job
here, catching a regression before it reached the repo, which is the point of
having it.
