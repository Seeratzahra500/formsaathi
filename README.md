# FormSaathi

Assignment 3 (AI-4009 Generative AI, FAST-NUCES). Pure Product track.

FormSaathi helps applicants fill in the HEC Degree Attestation form. A browser
extension reads field labels on the live form and shows an explanation, status
and citation for the focused field. It never fills in or submits the form.

## Layout

| Folder | Contents | Owner |
|---|---|---|
| `ingestion/` | Source download, hashing, PDF extraction, chunking, embeddings into pgvector | Seerat |
| `backend/` | FastAPI service: `/explain`, `/rules/{portal}`, cache, logging, email | Huma |
| `extension/` | Chrome extension (Manifest V3, TypeScript): field detection, side panel, checks | Masooma |
| `rules/` | Manual-to-rules compiler (offline) and approved rule files | Masooma |
| `evaluation/` | Test sets, metric scripts, baselines, error analysis | All |
| `companion/` | Next.js companion page (demo, rule approval, dashboard) | Huma |

## Status

- [x] Repository scaffold
- [x] Source download and hashes (14 sources: the 4 original HEC pages, 9 section manuals in `manuals and docs/`, and the field-scan ground truth)
- [x] Extraction and chunking (169 chunks; OCR kicked in automatically on 2 screenshot-heavy manual pages)
- [x] Keyword (BM25-style) search over `form_chunks`, working now (`ingestion/search.py`)
- [ ] Embeddings into pgvector (in progress — see note below)
- [x] Retrieval test set (38 hand-labelled questions, `evaluation/retrieval_test_set.json`; target 60+)
- [x] Retrieval evaluation harness (`evaluation/evaluate_retrieval.py`: Recall@3/5, MRR, nDCG@5)
- [ ] Field records and coverage matrix

Embedding model: `intfloat/multilingual-e5-small` (not BGE-M3 as originally planned — BGE-M3's
2.2GB download stalled repeatedly on this network; e5-small is smaller and still multilingual
English/Urdu). `ingest.py index-text` loads chunks without embeddings so keyword search works
immediately; `ingest.py embed` adds the vector column once the model is downloaded.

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
