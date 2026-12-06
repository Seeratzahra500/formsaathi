# AI tool declaration

Team: Masooma Ali (23i-0623), Seerat E Zahra (23i-0640), Huma Taj (23i-0743). Track: Pure Product.
Course: AI-4009 Generative AI. This replaces the Assignment 3 declaration and covers Assignment 4.

**Items marked [TEAM TO CONFIRM] describe tool use by individual members that the author of this draft cannot
know. Each member must read this file, correct it, and add any tool not listed before it is submitted.**

## AI components inside the product (they are the product, not development aids)
| Tool | Used for | Where |
|---|---|---|
| Google Gemini `gemini-3.1-flash-lite` (API) | Writing explanations, examples, Urdu translations and the labelled "AI guess"; drafting validation rules offline | `ingestion/explain.py`, `rules/compile_rules.py` |
| `intfloat/multilingual-e5-small` (open model, local) | Embeddings for retrieval and label matching | `ingestion/search.py`, `backend/app/matcher.py` |
| Tesseract OCR | Text from manual pages that are images | `ingestion/ingest.py` |

## AI tools used to build the product and write the documents
| Tool | Used for | Notes |
|---|---|---|
| Claude Code (Anthropic) | Writing and reviewing code and tests (Docker and Compose, CI workflows, backend changes such as cache versioning, observability and the AI-busy fallback, extension fixes, evaluation scripts including the agreement and performance reports); writing the documents in `docs/`, the evaluation report, the paper draft and the pitch draft | Used through the Claude desktop app by Huma Taj. Every change went through a branch and a pull request with automated tests, and was run and checked by a team member. [TEAM TO CONFIRM scope] |
| Claude (Anthropic) / Claude Docs | Drafting the Assignment 3 proposal and its AI tool declaration | [TEAM TO CONFIRM; the Assignment 3 declaration is the source of truth for earlier work] |
| Other assistants, translation or grammar tools, or code generators used by any member | [TEAM TO CONFIRM; list the tool, the member and the purpose, or write "none"] | |

## What was not done with AI
- Ratings in the human evaluation (`evaluation/human_eval/ratings/`) were produced by two people outside the team, which the team attests; no LLM judge was used.
- Evaluation datasets were hand-labelled by team members, and the hand-written reference rules were written by team members. [TEAM TO CONFIRM]
- All numbers in the reports come from committed result files or from the request log and can be regenerated with the scripts named in the reports.

## Responsibility
Team members reviewed, ran and take responsibility for all submitted code and text. Generated text was checked against the
repository and result files; any figure that could not be verified was left out or marked as a limitation.
