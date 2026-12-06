# Human evaluation results (rubric D6)

40 items from the live system (`sample.json`; 23 Supported, 5 Partly, 12 Not documented), scored independently
by two raters from `ratings/rater_A_completed.csv` and `ratings/rater_B_completed.csv`. Reproduce with:

```bash
python3 evaluation/human_eval/agreement.py evaluation/human_eval/ratings/rater_A_completed.csv evaluation/human_eval/ratings/rater_B_completed.csv
```
Raw output: `human_eval_results.json`. No LLM-as-judge was used.

**Provenance.** Both raters are people outside the project team. The team collected the sheets and attests that the
ratings were made by hand by those two people, working separately. The sheets are stored unedited.

## Agreement

| Criterion | n | % exact | % within 1 point | Cohen's kappa | Reading |
|---|---|---|---|---|---|
| status_correct (Y/N) | 40 | 100.0% | n/a | 1.00 | almost perfect |
| correctness (0-2) | 28 | 85.7% | 100% | 0.44 (quad.-weighted) | moderate |
| groundedness (0-2) | 28 | 100.0% | 100% | 1.00 (quad.-weighted) | almost perfect |
| clarity (1-5) | 40 | 52.5% | 100% | 0.31 (quad.-weighted) | fair |
| urdu_quality (1-5) | 25 | 24.0% | 100% | 0.02 (quad.-weighted) | slight |

## Quality scores (mean of the two raters, Supported and Partly answers, n = 28)

| | Rater A | Rater B |
|---|---|---|
| correctness (0-2) | 1.79 | 1.93 |
| groundedness (0-2) | 1.86 | 1.86 |
| clarity (1-5, all 40) | 4.38 | 4.85 |
| Urdu quality (1-5, n = 25) | 4.20 | 4.96 |

Both raters marked 26 of the 28 Supported/Partly answers as having the right status, and the same two answers as
wrong (E21, marriage-related documents; E24, credit-card payment). Both scored those two answers 0 and 1
for groundedness/correctness, and commented that the cited text does not support the claim.

## Reading the low kappa on clarity and Urdu
The two raters never differ by more than one point, but Rater B scored higher on 19 of the 40 clarity items and on
19 of the 25 Urdu items, and Rater A never scored higher. That is a constant leniency offset, not disagreement
about which answers are better. Kappa punishes this heavily when scores are clustered in the 4-5 range, so
"within 1 point" (100%) is reported next to it.

## Limitations (read before citing the status figures)
1. **`status_correct` is not a reliable accuracy figure for "Not documented" answers.** Both raters marked all 12
   "Not documented" items as correct, so the perfect agreement is partly both raters accepting those answers.
   The sheet showed no cited passages for these items (the system retrieved none above its confidence gate), so
   a rater could only verify them by searching the manuals. Searching the indexed manuals shows several of these
   fields *are* mentioned: `Registration/Roll Number` is an explicit step in 6 chunks (e.g.
   `hec_detail_of_degree_manual:p4:122`), and `Gender`, `Marital Status` and `Father's Name` appear in the
   personal-details instructions. Whether a passing mention counts as "documented" is a judgement call, but
   `Registration/Roll Number` is a clear miss. Treat the 12 "Not documented" verdicts as unverified until they
   are re-rated against the manuals.
2. The status figure for Supported/Partly answers (26 of 28 judged right by both) is more reliable, because
   those rows show the cited text.
3. Two raters and 40 items: small, so kappa has wide uncertainty.
4. Urdu: only 25 items had an Urdu answer; neither rater's Urdu fluency is recorded here.

## Planned follow-up
Re-rate the 12 "Not documented" items with the top retrieved passages added to the sheet and the manuals open,
then recompute `status_correct`. System-side, retrieval/prompt changes for the missed fields (F7 in
`tester_findings.md`) are the next fix.
