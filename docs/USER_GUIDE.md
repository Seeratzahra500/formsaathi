# FormSaathi user guide and deployment runbook

# Part 1: Using FormSaathi (applicants)

FormSaathi explains each field of the HEC Degree Attestation form as you reach it. It never fills in or submits
anything, and it never reads what you type.

## Install the extension (Chrome)
1. Get the project folder (`git clone https://github.com/Seeratzahra500/formsaathi.git`) and keep the `extension/` folder.
2. Open `chrome://extensions`, switch on **Developer mode**, click **Load unpacked** and choose the `extension/` folder.
3. Open the extension's **Details → Extension options**, paste the backend URL you were given (for example
   `https://….trycloudflare.com`, no trailing slash) and click **Save**. The default, `http://localhost:8000`, works only if the backend runs on your own computer.
4. Sign in to `https://eservices.hec.gov.pk` and open the form. Reload the page after changing the URL.

## Use it
Click into any field. A panel opens on the right with the field's name and:

| You see | It means |
|---|---|
| **Supported** (green) | HEC's documents state this. Read the explanation and check the source tags (for example `hec_portal_manual:p63:310`) if you want to verify. |
| **Partly** (amber) | The documents cover only part of the field. |
| **Not documented** (red) | The documents we have do not cover this field. A box labelled **AI guess** may follow: it is general knowledge, not from HEC, and may be wrong. |
| **AI busy** (yellow) | The AI service was busy. The panel shows the relevant text straight from the HEC documents. Click another field and back, or wait a few seconds, for a written explanation. |
| "Could not reach the backend" | The server is not running or the URL in the options is wrong. |

Buttons: **اردو** switches to Urdu, **–** minimises the panel so it stops opening on every field, **×** closes it.

## Good to know
- First answer after the server starts can take 10–15 seconds; later answers for the same field are instant.
- If the HEC page changes, a yellow bar says explanations may be out of date.
- FormSaathi explains fields. It is not official advice; check the HEC portal for the final rules.
- Without the extension you can try the companion site (`http://localhost:8080/companion/` when run locally).

---

# Part 2: Deployment runbook (maintainers)

## What runs where
Two containers on one machine (backend on port 8000, companion site on 8080), an optional Cloudflare tunnel
container for a public URL, a Supabase Postgres database (external) and the Gemini API (external).

## Prerequisites
Docker with Compose, a Supabase project with the ingested chunks, a Gemini API key. Linux, macOS, or Windows with Git Bash or WSL (the helper script is bash).

## First-time setup
```bash
git clone https://github.com/Seeratzahra500/formsaathi.git && cd formsaathi
cp .env.example .env        # then edit .env
```
Fill in `DATABASE_URL` (Supabase session-pooler string) and `GEMINI_API_KEY`. Optional: `SMTP_*` for the email
checklist, and `CORS_ORIGINS` (comma-separated browser origins allowed to call the API; add the GitHub Pages
origin if the companion site is published there). `.env` is git-ignored: never commit it.

## Start
```bash
docker compose up --build      # backend :8000, companion :8080/companion/
./scripts/demo.sh              # same, plus a public HTTPS URL for the backend (Cloudflare quick tunnel)
./scripts/demo.sh stop         # stop everything
```
The tunnel URL changes on every start and works only while this machine and Docker are running. Send the new URL
to anyone testing, and have them paste it into the extension options. The first `/explain` after a start loads the
embedding model and takes about 15 seconds.

## Verify
```bash
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8000/docs                      # 200
curl -s -X POST http://localhost:8000/explain -H 'Content-Type: application/json' \
  -d '{"portal":"hec_attestation","lang":"en","fields":[{"label":"Profile Picture","section":"Personal Info"}]}'
docker compose run --rm backend pytest -q                                                # 16+ tests, real DB and Gemini
```
Expect `"status": "Supported"` with citations.

## Continuous integration
`.github/workflows/ci.yml` runs on every pull request and push to `main`: the rule interpreter tests (must be 100%),
both Docker builds, and the backend tests against the live services when the repository secrets `DATABASE_URL` and
`GEMINI_API_KEY` exist (Settings → Secrets and variables → Actions → Secrets; never use *Variables* for keys). Use a separate Gemini key for CI so
test runs do not use the demo key's quota.

## Publish the companion site (optional)
Settings → Pages → Source: GitHub Actions; add the repository variable `BACKEND_URL` (the backend's public URL, not secret).
`deploy.yml` then publishes `companion/`, `evaluation/` and `rules/` on each push to `main`.

## Routine operations
| Task | How |
|---|---|
| See latency, cost and failure rates | `python3 evaluation/performance_report.py --since YYYY-MM-DD` (reads `explain_logs`) |
| Change a prompt or the model | Edit and redeploy. Answers are cached under a hash of the prompts and the model name, so old answers are ignored and regenerate on demand. |
| Refresh the HEC documents | Update `ingestion/sources.json`, run `ingest.py download`, `extract`, `chunk`, `index-text`, `embed` (see the README), then redeploy. |
| Rotate a key | Create the new key, update `.env` (and the GitHub secret), `docker compose up -d`, then revoke the old one. |
| Review quality | `evaluation/` scripts and `evaluation/human_eval/` |

## Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| Panel says "could not reach the backend" | Wrong or expired URL, backend stopped, or the extension has not been reloaded after an update | Check the URL in the options; `curl <url>/docs`; click reload on the extension card in `chrome://extensions` |
| "AI busy" panels, or `429 RESOURCE_EXHAUSTED` in `docker compose logs backend` | Gemini free-tier limit (15 requests per minute) | Wait about 30 seconds. Avoid opening many uncached fields at once; use a separate key for CI. |
| Everything "Not documented" at once | Database unreachable or retrieval failing | `docker compose logs backend`; confirm `DATABASE_URL` and that the Supabase project is not paused |
| `/explain` returns 500 with "tenant/user not found" | Supabase project paused or wrong connection string | Restore the project in the Supabase dashboard; re-copy the session-pooler string |
| `demo.sh` prints a URL but checks fail with 405 | Used an old copy of the script that matched Cloudflare's own API address | `git pull` |
| Companion shows "No live backend reachable" | Backend URL empty or wrong; request longer than the timeout | Paste the current URL; wait for a cold start |
| Browser blocks the API call | The page's origin is not in `CORS_ORIGINS` | Add the origin and restart the backend |
| A wrong answer keeps coming back | Answer cached under the current version | Fix the cause and change the prompt (new version), or delete that row from `explain_cache` |
