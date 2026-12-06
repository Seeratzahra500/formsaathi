# FormSaathi

AI-4009 Generative AI, FAST-NUCES. Pure Product track. Team: Masooma Ali (23i-0623),
Seerat E Zahra (23i-0640), Huma Taj (23i-0743).

FormSaathi helps applicants fill in the HEC Degree Attestation form. A browser
extension reads field labels on the live form and shows an explanation, status
and citation for the focused field, in English or Urdu. It never fills in or submits
the form and never reads what you type.

## Quick start

```bash
cp .env.example .env              # fill in DATABASE_URL and GEMINI_API_KEY (never commit .env)
docker compose up --build         # backend http://localhost:8000/docs, companion http://localhost:8080/companion/
./scripts/demo.sh                 # same, plus a public HTTPS URL for the backend (Cloudflare tunnel)
docker compose run --rm backend pytest -q   # 16 backend tests against the real DB and Gemini
```
Load the extension from `extension/` (`chrome://extensions` → Developer mode → Load unpacked) and set its backend
URL in the options page. Full instructions and the deployment runbook: [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md).

**Deployed product:** there is no always-on host. The backend is exposed with `./scripts/demo.sh`, which prints a public
`https://….trycloudflare.com` URL while the host machine runs; the URL changes on every start. [Replace this line with
the live link before submission.] Repository: https://github.com/Seeratzahra500/formsaathi

## Documentation

| Document | What it is |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Diagram, components, data model, AI vs deterministic parts |
| [`docs/AI_CARD.md`](docs/AI_CARD.md) | Per AI component: models, data, results, limits, risks, safeguards |
| [`docs/EVALUATION_REPORT.md`](docs/EVALUATION_REPORT.md) | Product evaluation report (tests, AI evaluation, performance, safety) |
| [`docs/PRD.md`](docs/PRD.md) | Product requirements and acceptance criteria |
| [`docs/API.md`](docs/API.md), [`docs/openapi.json`](docs/openapi.json), [`CONTRACT.md`](CONTRACT.md) | API documentation |
| [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md) | User guide and deployment runbook |
| [`docs/AI_TOOL_DECLARATION.md`](docs/AI_TOOL_DECLARATION.md) | AI tool declaration |
| [`evaluation/human_eval/RESULTS.md`](evaluation/human_eval/RESULTS.md) | Human evaluation: protocol, ratings, agreement |
| [`evaluation/error_analysis.md`](evaluation/error_analysis.md) | Error analysis |

## Current status (Assignment 4)

Done: ingestion, retrieval, RAG explanation writer, FastAPI backend, Chrome extension, companion site, rule compiler,
label matcher; Docker and Compose; GitHub Actions CI; version-keyed cache; request logging with model and prompt
versions; "AI busy" fallback that shows the HEC text; human evaluation (two raters, 40 items); performance report.
Known gaps: the label matcher is weak (62%); label variants such as `Father's Name` can return "Not documented"; the
"Partly" status is unreliable; the rules and checklist are served by the API but not shown in the extension; the
public URL needs a running host machine; test sets are below the 100-example guideline (see the evaluation report).

## Layout

| Folder | Contents | Owner |
|---|---|---|
| `ingestion/` | Source download, hashing, PDF extraction, chunking, embeddings into pgvector | Seerat |
| `backend/` | FastAPI service: `/explain`, `/rules/{portal}`, cache, logging, email | Huma |
| `extension/` | Chrome extension (Manifest V3, plain JavaScript): field detection, side panel | Masooma |
| `rules/` | Manual-to-rules compiler (offline) and approved rule files | Masooma |
| `evaluation/` | Test sets, metric scripts, baselines, error analysis, human evaluation, performance report | All |
| `docs/` | Architecture, AI card, PRD, API docs, user guide and runbook, evaluation report, tool declaration | All |
| `companion/` | Static companion site (demo, results dashboard, field coverage, rules browser) | Huma |

## Status (Assignment 3 build log)

- [x] Repository scaffold
- [x] Source download and hashes (15 sources: the 4 original HEC pages, 10 section manuals in `manuals and docs/` — including the 100-page `Portal-Manual.pdf`, a full eServices walkthrough covering every form end-to-end, added after the other manuals and ingested alongside them — and the field-scan ground truth)
- [x] Extraction and chunking (394 chunks; OCR kicked in automatically on 9 screenshot-heavy manual pages)
- [x] Keyword (BM25-style) search over `form_chunks` (`ingestion/search.py`)
- [x] Embeddings into pgvector (`intfloat/multilingual-e5-small`, 233 chunks)
- [x] Retrieval test set (62 hand-labelled questions, `evaluation/retrieval_test_set.json` — past the plan's 60+ target)
- [x] Retrieval evaluation harness (`evaluation/evaluate_retrieval.py`: Recall@3/5, MRR, nDCG@5)
- [x] Field records and coverage matrix (42 fields, `evaluation/field_records.json`; 64% supported, 12% partly, 24% not documented from current sources)
- [x] Explanation writer (RAG answer generation with citations, Urdu; a 0.75 similarity threshold exists but never binds, see `docs/AI_CARD.md`) — `ingestion/explain.py`, Gemini (`gemini-3.1-flash-lite`)
- [x] Explanation evaluation harness + results (74 questions, `evaluation/evaluate_explanations.py` — past the plan's 60+ target)
- [x] FastAPI backend (`backend/`): `/explain`, `/rules`, `/checklist`, `/email-checklist`, `/match-field` — 16/16 tests passing against the live DB and Gemini key
- [x] Manual-to-rules compiler (`rules/`): 19 approved rules, 100% functional test pass rate
- [x] Label-to-field matcher (`backend/app/matcher.py`): exact-match + `multilingual-e5-small` embedding similarity, no training; 62% accuracy / macro-F1 0.58 on a 50-label test set (`evaluation/matcher_test_set.json`) — see backend/README.md for the honest limitations
- [x] Chrome extension (`extension/`): field detection, side panel — Personal Details tab verified against the live, authenticated HEC form (required-marker and section detection confirmed correct; a real radio-group bug found and fixed — see extension/README.md); other tabs still unverified
- [x] Companion site (`companion/`): static demo + dashboard + coverage/rules browser
- [x] Full 13-section proposal + AI tool declaration, drafted as a Claude Docs artifact
- [x] Prompt-injection safety tests: 12/12 passed against the real pipeline (`evaluation/injection_test_set.json` / `evaluate_injection.py`) — (correction: later measurement showed the 0.75 similarity threshold never fires, with best-chunk similarity 0.83 to 0.87 on these labels, so the refusals came from the model and the citation check, not from a gate)
- [x] Real `gemini-3.1-flash-lite` pricing looked up ($0.25/M input, $1.50/M output tokens, ai.google.dev) and wired into `backend/app/metrics.py`'s cost tracking, replacing the earlier placeholder

Embedding model: `intfloat/multilingual-e5-small` (not BGE-M3 as originally planned — BGE-M3's
2.2GB download stalled repeatedly on this network; e5-small is smaller and still multilingual
English/Urdu). `ingest.py index-text` loads chunks without embeddings so keyword search works
immediately; `ingest.py embed` adds the vector column once the model is downloaded.

### Retrieval evaluation results (62-question test set — past the plan's 60+ target)

| method | recall@3 | recall@5 | MRR | nDCG@5 | median latency |
|---|---|---|---|---|---|
| keyword (BM25-style, OR-of-terms) | 0.40 | 0.53 | 0.32 | 0.36 | ~0.5s |
| **vector only** | **0.84** | **0.85** | **0.69** | **0.72** | ~0.2s |
| hybrid (RRF) | 0.71 | 0.82 | 0.53 | 0.60 | ~0.5s |

(Grown from a 38-question seed set, which scored 0.29/0.87/0.82 keyword/vector/hybrid
recall@5 respectively — the ranking and the vector-only conclusion both held up at scale.)

Keyword search originally used `plainto_tsquery` (AND of every term), which returns zero
rows whenever even one word in the question is missing from a short chunk — e.g. it missed
a question containing the chunk's own distinctive term "PGD" because the chunk didn't also
contain "attestation". Switching to an OR of the query's lexemes roughly doubled keyword
recall@5 (0.29 to 0.50) and fixed that case for keyword and hybrid. However, this also
widened what reciprocal-rank-fusion merges into hybrid, and net hybrid recall@5 ended up
*below* vector-only (0.82 vs 0.87) on this test set — by the plan's own tie-breaking rule
("pick the best primary metric; within 2 points, the cheaper one wins"), **vector-only is
the better primary method here**, a 5-point gap. Hybrid still catches specific
keyword-friendly questions vector alone misses (worth keeping as a documented alternative
in the proposal's technical-alternatives section), but would need smarter fusion (e.g.
weighting keyword hits by score, not just rank) to beat vector-only outright — flagged as
future work rather than tuned further here. Latency numbers vary with this network's DB
round-trip time (seen anywhere from under 1s to 5-8s/query tonight); re-measure on a normal
connection before the final submission. Full per-query results:
`evaluation/retrieval_results.json`.

### Explanation writer evaluation results (74-question test set — past the plan's 60+ target)

62 Supported + 10 Not documented + 2 new, genuinely-grounded Partly cases:

| | RAG (hybrid retrieval) | no-retrieval baseline (same LLM) |
|---|---|---|
| Status accuracy | **89.2%** | 70.3% |
| Hallucination rate | **1.4%** (1/74) | 10.8% |
| Citation precision (mean, Supported items) | 65.3% | n/a |

(A smaller 48-question run after the prompt fix below scored 95.8%/0%/70.8% — growing
the test set to 74 found a fresh hallucination and 2 "Partly" misses the smaller set
never exercised, which is the point of growing it: a bigger, more varied set finds more
real edge cases, it doesn't mean the model got worse.) The prompt fix (naming a field is
not evidence; the specific fact must be stated) eliminated hallucination on the original
10-item Not-documented set; at 74 questions the system still mostly fails safe (6 of 7
misses are "Not documented" false negatives), but two new findings are open: one fresh
hallucination on a question the smaller set didn't cover, and a tendency to collapse
"Partly" into "Not documented" rather than use the middle category reliably. Full
before/after, all 6 grouped causes, and planned fixes: `evaluation/error_analysis.md`.
Full per-question results: `evaluation/explanation_results.json`.

## Run with Docker

Needs Docker and a `.env` (`cp .env.example .env`, then fill in `DATABASE_URL` and `GEMINI_API_KEY`).

```bash
docker compose up --build            # backend on :8000, companion site on :8080/companion/
./scripts/demo.sh                    # same, plus a public HTTPS URL for the backend via a Cloudflare tunnel
./scripts/demo.sh stop               # stop everything
```

API docs: `http://localhost:8000/docs`. The tunnel URL changes on every start, and it only
works while the machine running it is on. Paste it into the extension's options page (backend URL).
If the companion site is opened from a different origin (e.g. GitHub Pages), add that origin to
`CORS_ORIGINS` in `.env`. Backend tests: `cd backend && pytest -v` (live DB and Gemini, needs the same `.env`).

The companion site is published to GitHub Pages by `.github/workflows/deploy.yml` once the repo variable
`BACKEND_URL` is set and Pages is switched to "GitHub Actions".

## Setup (ingestion)

```bash
cd ingestion
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python ingest.py download      # fetch sources listed in sources.json, record hashes
python ingest.py extract       # PyMuPDF text, OCR only where a page has no text
python ingest.py chunk         # 200-400 word chunks with source, page, section tags
python test_connection.py      # verify DATABASE_URL and pgvector
python ingest.py index-text    # load chunks for keyword search (no model download needed)
python ingest.py embed         # add multilingual-e5-small embeddings (needs the model download)
python search.py "some question"            # quick manual check of keyword + hybrid search
python ../evaluation/evaluate_retrieval.py   # Recall@3/5, MRR, nDCG@5 vs the test set
```

Secrets go in environment variables or a `.env` file. Never commit `.env`.
