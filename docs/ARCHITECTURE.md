# FormSaathi architecture

FormSaathi explains the fields of the HEC Degree Attestation web form while the applicant fills it in. It never
reads typed values and never fills in or submits the form.

## System diagram

```mermaid
flowchart LR
    subgraph Browser
        EXT["Chrome extension (MV3)<br/>content.js: detect field, side panel<br/>background.js: relays API calls"]
        CMP["Companion site<br/>(static, nginx / GitHub Pages)"]
    end
    EXT -- "POST /explain (label, section)" --> API
    CMP -- "POST /explain, GET /rules" --> API
    subgraph Backend["Backend (FastAPI, Docker)"]
        API["API layer<br/>/explain /match-field /rules /checklist /email-checklist"]
        CACHE["Response cache<br/>(version-keyed)"]
        RET["Retrieval<br/>e5-small embeddings + pgvector"]
        GATE["Similarity threshold 0.75<br/>(never binding in our tests)"]
        GEN["Explanation writer<br/>Gemini + citation validation + Urdu"]
        MATCH["Label matcher<br/>exact + e5 similarity"]
        RULES["Rules (approved JSON) / checklist (static)"]
        LOG["Request log<br/>latency, tokens, cost, versions, errors"]
    end
    API --> CACHE
    API --> MATCH
    API --> RULES
    CACHE -- miss --> RET --> GATE --> GEN
    GEN --> LOG
    CACHE --> LOG
    RET <--> DB[("Supabase Postgres<br/>form_chunks, explain_cache, explain_logs")]
    CACHE <--> DB
    LOG --> DB
    GEN -- "LLM call" --> GEM["Gemini API<br/>gemini-3.1-flash-lite"]
    subgraph Offline["Offline pipeline (ingestion/, rules/)"]
        ING["Download → extract (PyMuPDF, OCR) → chunk → embed"]
        RC["Rule compiler (LLM draft → human-approved JSON)"]
    end
    ING --> DB
    RC --> RULES
```

## Components and responsibilities

| Component | Where | Responsibility |
|---|---|---|
| Chrome extension | `extension/` | Detects the focused HEC form field (label, section, kind), asks the backend for an explanation, shows it in a side panel (English/Urdu, status, citations, separate "AI guess" box, "AI busy" state). Sends only labels, never typed values. `background.js` makes the network calls because content-script requests run in the page's origin. |
| Companion site | `companion/` | Static page to try the explainer without the extension, plus the results dashboard, field coverage and rules browser. |
| API layer | `backend/app/main.py` | The five endpoints in `CONTRACT.md` and `docs/openapi.json`; CORS; request logging. |
| Response cache | `backend/app/cache.py` | Stores answers per (portal, label, language). A row is used only if its `version` (model + prompt hash) matches, so changing a prompt or the model refreshes answers. "Not documented" and "Unavailable" answers are never cached. |
| Retrieval | `ingestion/search.py` | Embeds the label with `multilingual-e5-small` and finds the nearest manual chunks in pgvector (cosine). Keyword and hybrid (RRF) search exist as evaluated alternatives. |
| Similarity threshold | `ingestion/explain.py` | Intended to skip the LLM and answer "Not documented" when the best chunk's cosine similarity is below 0.75. **Measured: it never fires** (best chunk 0.81 to 0.93 on all 74 test questions and 12 injection labels, including undocumented ones), so it saves no cost and filters nothing; refusals come from the writer model and the citation check. |
| Explanation writer | `ingestion/explain.py` | Gemini writes a JSON answer grounded only in the retrieved chunks; Pydantic validation; every citation must be one of the retrieved chunk ids; one retry; Urdu translation in a second call; a separately labelled "AI guess" when the field is undocumented. |
| Failure handling | `ingestion/explain.py`, `backend/app/main.py` | If the LLM call itself fails (e.g. rate limit) the answer is `Unavailable`: the top retrieved HEC passages verbatim plus a retry hint, not cached. |
| Label matcher | `backend/app/matcher.py` | Maps a page label to one of the 42 known `field_id`s: exact normalised match, else embedding similarity with a calibrated threshold (0.85). |
| Rules | `rules/`, `GET /rules/{portal}` | 19 human-approved validation rules in a 7-type JSON schema, drafted by an LLM from the manuals and checked by an interpreter against 33 functional tests. |
| Checklist | `backend/app/checklist.py`, `GET /checklist/{portal}`, `POST /email-checklist` | Static documents-required checklist taken from the HEC page text; optional email via SMTP. |
| Ingestion pipeline | `ingestion/ingest.py` | Downloads the 15 sources with hashes, extracts text (OCR only for pages without text), chunks (394 chunks), embeds (233 chunks of at least 20 words). |
| Observability | `backend/app/metrics.py`, table `explain_logs` | Per request: cache hit, status, latency, token counts, approximate cost, model, prompt version, embedding model, number of LLM calls, error. |
| Delivery | `docker-compose.yml`, `.github/workflows/` | Docker Compose starts backend and companion (`scripts/demo.sh` adds a Cloudflare tunnel for a public URL); GitHub Actions runs tests and Docker builds on every change and publishes the companion site to GitHub Pages. |

## Data model (Supabase Postgres + pgvector)

| Table | Columns (main) | Written by |
|---|---|---|
| `form_chunks` | `chunk_id` (PK, `source:page:n`), `source_id`, `portal`, `source_version`, `source_sha256`, `page`, `section`, `manual_section`, `text`, `word_count`, `embedding vector(384)` | ingestion |
| `explain_cache` | PK (`portal`, `field_label`, `lang`), `explanation`, `example`, `status`, `citations` (JSONB), `ai_fallback` (JSONB), `version`, `created_at` | backend |
| `explain_logs` | `id`, `portal`, `field_label`, `lang`, `cached`, `status`, `latency_ms`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `approx_cost_usd`, `model`, `prompt_version`, `embed_model`, `n_llm_calls`, `error`, `created_at` | backend |

Static data in the repo: `evaluation/field_records.json` (the 42 known fields), `rules/approved_rules.json`,
`ingestion/sources.json`, `ingestion/data/` (extracted text, not committed).

## Which parts use AI and which are deterministic

| Part | AI or deterministic | Notes |
|---|---|---|
| Field detection in the extension | Deterministic | DOM inspection, label fallbacks, visibility checks. |
| Embedding and similarity search | AI (pre-trained embedding model, not fine-tuned) | `intfloat/multilingual-e5-small`, runs inside the backend container. |
| Similarity threshold | Deterministic | A fixed threshold on cosine similarity; not effective with this embedding model (see above). |
| Explanation text, example, Urdu translation, AI guess | **Generative AI** | Gemini `gemini-3.1-flash-lite`. |
| Citation validation, schema validation, status handling | Deterministic | Rejects any citation not in the retrieved set. |
| Cache, request log, API, CORS | Deterministic | |
| Label matcher | Deterministic first, then AI | Exact match first; embedding similarity only as a fallback. |
| Rule drafting | AI (offline, LLM) | Output is reviewed and approved by a human before use. |
| Rule checking | Deterministic | `rules/interpreter.py`. No AI is used for checks such as dates or patterns. |
| Checklist | Deterministic | Static text from the HEC page. |

Rule validation is deliberately not done by AI, and the extension does not duplicate the portal's own server-side
validation. A client-side checks engine was built and then removed for that reason.

## Request flow for one field

1. The extension detects the focused field and sends `{portal, lang, fields:[{label, section}]}` to `/explain`.
2. The backend looks up the cache (same label, language and current version). A hit returns in about 0.3 s.
3. On a miss, retrieval returns the top chunks. (A 0.75 similarity threshold exists but never binds in practice, so the model is called.)
4. Otherwise Gemini answers from those chunks. A bad or ungrounded answer is retried once, then reported as "Not documented". If the call fails (rate limit, outage) the answer is "Unavailable" with the retrieved HEC text.
5. The answer is cached (unless "Not documented" or "Unavailable"), logged, and returned.

## Deployment

- **Local / demo:** `docker compose up --build`, or `./scripts/demo.sh` for a public HTTPS URL through a Cloudflare quick tunnel (the URL changes on each start and works only while the host machine runs).
- **Database:** an external Supabase Postgres project (not part of Compose).
- **Secrets:** `.env` only (`DATABASE_URL`, `GEMINI_API_KEY`, optional SMTP); GitHub Actions secrets for CI. Nothing secret is committed.
- **CI/CD:** `.github/workflows/ci.yml` (rule tests, Docker builds, live API tests) and `deploy.yml` (companion site to GitHub Pages).
