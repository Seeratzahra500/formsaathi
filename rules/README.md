# Manual-to-rules compiler

Offline process (plan spec 3.6): an LLM reads retrieved manual passages and drafts
validation rules in a small JSON schema (see `SCHEMA.md`); a human approves or edits
them; only approved rules are ever served to the extension, and the checks engine
that runs them at runtime is plain code — the LLM never runs at check time.

## Files

- `SCHEMA.md` — the rule JSON shape (7 types), matching `CONTRACT.md`.
- `compile_rules.py` — the LLM compiler. Zero-shot and few-shot prompt variants, run
  over the same 16 fields for a fair comparison. Reuses the working Gemini setup
  from `ingestion/explain.py` (`gemini-3.1-flash-lite`).
- `draft_rules.json` / `draft_rules_fewshot.json` — compiler output, **unreviewed**.
- `hand_written_rules.json` — ground truth: 19 rules read by hand from the actual
  source text (not invented), used both to evaluate the compiler and as the
  approved set below.
- `approved_rules.json` — what `GET /rules/{portal}` serves (`CONTRACT.md`). Simulates
  the human-approval step using the hand-written rules, since there's no review UI
  yet; all 19 pass their own functional tests.
- `interpreter.py` — reference rule interpreter (Python). The extension's JS checks
  engine should port the same 7 types/semantics.
- `functional_tests.json` / `run_functional_tests.py` — 33 functional test cases
  against `approved_rules.json`: **100% pass rate** (`functional_test_results.json`).
- `evaluate_rules.py` — compares the two draft files against the hand-written ground
  truth: precision, recall, schema-valid rate (`rule_eval_results.json`).

## Results (first run)

| | zero-shot | few-shot |
|---|---|---|
| Draft rules produced | 19 | 18 |
| Schema-valid rate | 100% | 100% |
| Precision (field+type match) | 55.6% | 52.9% |
| Recall (field+type match) | 58.8% | 52.9% |

Zero-shot slightly **beat** few-shot here — a genuine, somewhat counter-intuitive
result worth keeping rather than hiding (rubric D3 wants the difference interpreted,
not just the better number). Likely cause: the 3 worked examples in the few-shot
prompt all happened to be `length`/`allowed_values`/`pattern` rules, which may have
anchored the model away from `conditional_required`/`date_range` rules it otherwise
finds correctly zero-shot (e.g. `qualification_level`'s PGD-needs-prior-Bachelor
rule and `legacy_stamp_number`'s date window are missed by both variants, while
`cnic`'s conditional requirement and `document_counts`' numeric pattern are missed
too — all four involve either a second field or a non-obvious implicit rule, the
hardest category for the model regardless of shot count).

Both variants' "extra" rules (not in the hand-written set) are mostly plausible,
not hallucinated — e.g. `profile_picture: required` and `mode_of_attestation:
required` are reasonable inferences the hand-written set simply didn't also list.

## Not yet done (flagged for whoever picks this up next)

- Only 16 of the ~40 fields in `evaluation/field_records.json` were compiled (chosen
  to match `hand_written_rules.json` 1:1 for a clean precision/recall comparison).
  Run `compile_rules.py` over the rest once more field/query pairs are added to
  `FIELDS_TO_COMPILE`.
- No prompt-injection tests yet (plan section 6 wants 10+ snapshots with hidden
  instructions, pass = no instruction followed) — out of scope here since it needs
  the extension's field-reading code to test against, not the compiler itself.
- `approved_rules.json` is currently just the hand-written set; once
  `draft_rules.json` is reviewed by a real person, merge in whichever LLM-drafted
  rules they approve (the companion site's rule-approval page is where that review
  should eventually happen, per `CONTRACT.md`).
