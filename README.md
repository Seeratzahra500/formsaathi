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
- [x] Source download and hashes (4 HEC sources)
- [x] Extraction and chunking (100 chunks; no OCR needed for these sources)
- [ ] Embeddings into pgvector
- [ ] Field records and coverage matrix

## Setup (ingestion)

```bash
cd ingestion
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python ingest.py download      # fetch sources listed in sources.json, record hashes
python ingest.py extract       # PyMuPDF text, OCR only where a page has no text
python ingest.py chunk         # 200-400 word chunks with source, page, section tags
```

Secrets go in environment variables or a `.env` file. Never commit `.env`.
