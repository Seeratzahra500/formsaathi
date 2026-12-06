# Where the content for E1 to E5 already exists

Use this to assemble a final report. Every item is a file in the repository; "log" means the request log table
`explain_logs` in the database, summarised by `evaluation/performance_report.py`.

| Rubric item | What it needs | Where it exists |
|---|---|---|
| **E1 System description** | Problem, users, system overview, architecture | `docs/PRD.md` sections 1 to 3 (problem, users, scope). `docs/ARCHITECTURE.md` (diagram, components, data model, AI vs deterministic parts, request flow, deployment). Paper sections I to III in `paper/overleaf/main.tex` and the figure `paper/overleaf/figures/architecture.png`. `README.md` (layout, quick start). |
| **E2 AI components and evaluation summary** | Each AI component justified, evaluation results summarised | `docs/AI_CARD.md` (one entry per component: model, data, results, limits, risks, safeguards). `docs/EVALUATION_REPORT.md` sections 1 and 3 to 6. Paper sections IV and V. Raw results: `evaluation/retrieval_results.json`, `explanation_results.json`, `matcher_results.json`, `injection_results.json`, `rules/rule_eval_results.json`, `evaluation/human_eval/human_eval_results.json`. Failure groups: `evaluation/error_analysis.md`. |
| **E3 Demonstration scenario and limitations** | Realistic scenario; limitations | Paper section VI (scenario, two failures) and VII (limitations). `evaluation/human_eval/tester_findings.md` (pilot incidents F1 to F7 with verified causes and fixes). `docs/EVALUATION_REPORT.md` sections 9 and 10. `docs/PRD.md` section 6 (known limitations). `Demo/` (live-portal screenshots), `paper/overleaf/figures/panel.png`. |
| **E4 Product evaluation report** | Functional tests and pass rate, AI results, performance and cost, safety tests, with evidence | `docs/EVALUATION_REPORT.md` (generated: `python3 evaluation/generate_evaluation_report.py`). Evidence: `backend/tests/test_api.py` (16 tests; CI runs on GitHub Actions), `rules/functional_test_results.json` (33 of 33), `evaluation/performance_results.json` (p50/p95, cost, failures; from the log), `evaluation/injection_results.json` (12 of 12), `evaluation/human_eval/RESULTS.md` (agreement, limitations). |
| **E5 Product documents** | Requirements with acceptance criteria, API documentation, user guide with deployment runbook | `docs/PRD.md` (section 4: acceptance criteria with the test that verifies each). `docs/API.md`, `docs/openapi.json`, `CONTRACT.md`. `docs/USER_GUIDE.md` (part 1 user guide, part 2 runbook and troubleshooting). |

## Gaps to know about before assembling
- None of the `docs/*.md` files has a PDF yet; the paper is the only PDF.
- The architecture diagram in `docs/ARCHITECTURE.md` is Mermaid (renders on GitHub, not in plain viewers); use `paper/overleaf/figures/architecture.png` elsewhere.
- The user guide has no screenshots; `Demo/` and `paper/overleaf/figures/panel.png` can be used.
- The 0.75 similarity threshold never fires (measured), so do not describe it as a defence. See `docs/AI_CARD.md`.
- "Not documented" ratings in the human evaluation are unverified; the evaluation report says so in section 10.
- Performance and cost come from development traffic, not a load test.
