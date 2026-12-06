# AI card: FormSaathi

One entry per AI component. Figures come from committed result files; the file is named next to each one. All
evaluation sets are small (see the data-size note in each entry) and the numbers should be read with that in mind.

## 1. Retrieval embeddings: `intfloat/multilingual-e5-small`

| | |
|---|---|
| **Model / version** | `intfloat/multilingual-e5-small` (Hugging Face), 384-dimensional, used as released: not fine-tuned. Runs locally in the backend container. |
| **Purpose** | Turn a form-field label (prefixed `query: `) and manual chunks (prefixed `passage: `) into vectors, and retrieve the nearest chunks by cosine similarity in pgvector. The same model backs the label matcher. |
| **Data** | 15 HEC sources (4 web pages, 10 section manuals including the 100-page portal manual, a field-scan document), 394 chunks; 233 chunks of at least 20 words are embedded. Source hashes are recorded. |
| **Evaluation** | 62 hand-labelled questions (`evaluation/retrieval_test_set.json`, results in `retrieval_results.json`). **Vector only: recall@3 0.84, recall@5 0.85, MRR 0.69, nDCG@5 0.72.** Alternatives: keyword (OR-of-terms) 0.40 / 0.53 / 0.32 / 0.36; hybrid (RRF) 0.71 / 0.82 / 0.53 / 0.60. Vector-only was chosen. |
| **Limitations** | Small test set (62). Some manual text is OCR output and reads poorly (page-number noise, merged lines). Retrieval is sensitive to label wording (typos, apostrophes), and does not normalise labels. A quantized ONNX build of this model gave 90.6% nearest-neighbour agreement with the torch vectors in a side test, so the stored vectors are specific to the exact runtime. |
| **Risks** | Retrieving a plausible but wrong passage and letting the writer build an answer on it. Retrieval always returns something: even a nonsense label retrieves passages with similarity around 0.84. |
| **Safeguards** | Citations are returned with every answer so users can check the source. A similarity threshold (cosine 0.75) exists in the code but is **not effective**: on the 74 test questions and 12 injection labels the best chunk always scored 0.81 to 0.93 (undocumented questions 0.81 to 0.86), so it never blocked a request. Refusals come from the writer model and the citation check. |

## 2. Explanation writer: Gemini `gemini-3.1-flash-lite`

| | |
|---|---|
| **Model / version** | Google `gemini-3.1-flash-lite` via the Gemini API (hosted; no fine-tuning). The system prompts are versioned by a hash recorded with every request (`prompt_version`, currently `e0d9d0aa`). |
| **Purpose** | Write a grounded English explanation, an example and an Urdu translation of a form field from the retrieved passages; set the status (Supported / Partly / Not documented); and, only for undocumented fields, a separately labelled "AI guess". |
| **Data** | Retrieved manual passages for one field label at a time. Field labels and section names are sent; typed form values never are. No user data is stored beyond the label and the generated answer. |
| **Evaluation** | 74 questions (62 Supported, 10 Not documented, 2 Partly), `evaluation/explanation_results.json`. **RAG: status accuracy 89.2%, hallucination rate 1.4% (1 of 74).** Same LLM without retrieval: 70.3% and 10.8%. Mean citation precision 65.3% on Supported items. **Human evaluation** (`evaluation/human_eval/RESULTS.md`): two independent raters, 40 items; correctness mean 1.79 and 1.93 out of 2, groundedness 1.86 for both, status judged correct for 26 of 28 Supported/Partly answers by both raters; agreement kappa 1.00 (status), 0.44 (correctness), 1.00 (groundedness). |
| **Limitations** | The "Partly" category is unreliable (the model often reports "Not documented" instead). It can decline a documented field when the label wording differs (for example `Father's Name` vs `Father Name`). Both raters accepted every "Not documented" answer as correct although some of those fields are mentioned in the manuals, so the status accuracy for "Not documented" is unverified. The free-tier API limit (15 requests per minute) can make an answer unavailable under bursts. |
| **Risks** | Hallucinated requirements presented as official; stale answers; users trusting a wrong "Not documented"; an uncited guess being mistaken for a documented fact. |
| **Safeguards** | Answers must cite retrieved chunks and any citation outside the retrieved set is rejected; one retry then fail safe; the "AI guess" is shown in its own labelled box and never changes status or citations; a failed API call is reported as "AI busy" with the verbatim HEC text instead of "Not documented"; the cache is keyed by model and prompt version; 12 of 12 prompt-injection tests pass (`injection_results.json`); every request is logged with model, prompt version, latency, tokens, cost and errors. |

## 3. Label-to-field matcher

| | |
|---|---|
| **Model / version** | Rules plus the same `multilingual-e5-small` embeddings. No training. Threshold 0.85, calibrated by a sweep on its test set. |
| **Purpose** | Map an on-page label (including reworded and Urdu labels) to one of the 42 known field ids, or "unknown". |
| **Data** | 50 labelled labels (`evaluation/matcher_test_set.json`). |
| **Evaluation** | `evaluation/matcher_results.json`: exact match only: accuracy 0.20, macro-F1 0.01; exact + word overlap: 0.30 / 0.14; **exact + embedding (chosen): accuracy 0.62, macro-F1 0.58**. |
| **Limitations** | Weak: roughly 4 in 10 labels are mapped wrongly or marked unknown. Small test set. |
| **Risks** | Showing the explanation of a different field. |
| **Safeguards** | Below the threshold it returns "unknown" rather than guessing; exact match is tried first; it is documented as a known weak point. |

## 4. Rule compiler

| | |
|---|---|
| **Model / version** | Gemini `gemini-3.1-flash-lite`, zero-shot and few-shot prompts, run offline. |
| **Purpose** | Draft validation rules (required, pattern, length, allowed values, date range, cross-field equality, conditional required) from the manuals as JSON. A person approves the rules; only approved rules are served. |
| **Data** | The HEC manuals; 19 approved rules, hand-grounded, scored against a hand-written rule set (`rules/hand_written_rules.json`). A draft rule counts as correct when a hand-written rule has the same field and rule type. |
| **Evaluation** | `rules/rule_eval_results.json`: schema-valid output 100% for both prompts; **zero-shot precision 0.56, recall 0.59; few-shot precision 0.53, recall 0.53** against the hand-written set. The interpreter passes 33 of 33 functional tests (`rules/functional_test_results.json`). |
| **Limitations** | Precision and recall around 0.5-0.6: the drafts need human review. Few-shot did not beat zero-shot. The rules are served by the API but are not yet used by the extension. |
| **Risks** | An incorrect rule being published as official. |
| **Safeguards** | Human approval before use; rules are checked by a deterministic interpreter, not by AI. |

## 5. OCR: Tesseract (ingestion only)

Used on manual pages without a text layer (about 9 pages, mostly screenshots). Not evaluated separately; OCR
errors are visible in some chunks (for example `P a g e 6 | 99`) and can lower retrieval quality.

## Cross-cutting

- **Provider dependency:** generation depends on a hosted API and its rate limits. There is no second provider.
- **Not evaluated:** performance on languages other than English and Urdu; non-HEC portals.
- **Cost:** about US$0.0009 per uncached request on average (see `evaluation/performance_results.json`).
- **Responsible use:** FormSaathi explains fields from public HEC material. It does not give legal or official advice and says so when a field is not documented.
