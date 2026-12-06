# Human evaluation protocol (rubric D6)

Two raters independently score a sample of FormSaathi outputs. Agreement between them is reported.
No LLM-as-judge is used, so there is no judge to validate against these ratings.

## Sample
`build_sample.py` generates 40 items from the running system (real `/explain` output, English and Urdu):

| Stratum | n | Source |
|---|---|---|
| Form fields | 18 | `evaluation/field_records.json` (all field kinds; always includes Father Name, Country, District, City, Middle Name, Gender, Marital Status) |
| Question-style, documented | 10 | `evaluation/explanation_test_set.json` (Supported / Partly) |
| Question-style, not documented | 6 | `evaluation/explanation_test_set.json` (Not documented) |
| Edge cases | 6 | typo, apostrophe, lowercase, sign-in page field, two out-of-scope questions |

Items are shuffled with a fixed seed and the stratum is hidden from raters.

## Rules for raters
1. Rate **alone**, from your own copy of the sheet. Do not discuss items until both sheets are submitted.
2. Judge every item against the HEC manuals (`manuals and docs/`) and the **cited passages** shown in the sheet, not against what you think the form should say.
3. Leave a cell blank only where the criterion says N/A.

## Criteria
| Column | Scale | Meaning |
|---|---|---|
| `status_correct` | `Y` / `N` | Is the system's status (Supported / Partly / Not documented) the right one, given the manuals? A "Not documented" for a field the manuals do cover is `N`. |
| `correctness` | 0 / 1 / 2 | 2 = fully correct. 1 = correct but incomplete or partly wrong. 0 = wrong or misleading. N/A when the status is Not documented. |
| `groundedness` | 0 / 1 / 2 | 2 = every claim is supported by the cited passages. 1 = some claims are not. 0 = mostly unsupported (hallucinated). N/A when the status is Not documented. |
| `clarity` | 1-5 | 5 = clear, concise, useful to an applicant filling the form. 1 = confusing. |
| `urdu_quality` | 1-5 or blank | Only if you read Urdu: 5 = accurate and natural, 1 = wrong or unreadable. |
| `comment` | text | Anything surprising. Required whenever you score 0 or `N`. |

An item showing the "AI guess" box is judged on the grounded answer only; note in `comment` if the guess is harmful.

## Agreement (`agreement.py`)
Per criterion: items rated by both, % exact agreement, Cohen's kappa (unweighted for `status_correct`,
quadratic-weighted for the ordinal scales), and the list of disagreeing items. Kappa is read with the
Landis-Koch bands (< 0.2 slight, 0.2-0.4 fair, 0.4-0.6 moderate, 0.6-0.8 substantial, > 0.8 almost perfect).
Disagreements are listed for discussion afterwards; the raw independent ratings are what is reported.

## Run it
```bash
# 1. generate the sample (uses Gemini; paced to stay under the free-tier rate limit, about 10 minutes)
docker compose run --rm -v "$PWD/evaluation/human_eval:/app/evaluation/human_eval" backend \
  python /app/evaluation/human_eval/build_sample.py
# 2. each rater fills in their own copy: rating_sheet_rater_A.csv / rating_sheet_rater_B.csv
# 3. compute agreement
python3 evaluation/human_eval/agreement.py evaluation/human_eval/rating_sheet_rater_A.csv evaluation/human_eval/rating_sheet_rater_B.csv
```
