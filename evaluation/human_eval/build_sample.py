"""Generate the human-evaluation sample from the running system (see PROTOCOL.md).

Runs inside the backend container (needs DATABASE_URL and GEMINI_API_KEY). Calls the real /explain
endpoint, paced to stay under the Gemini free-tier limit of 15 requests/minute, and writes:
  sample.json, rating_sheet_rater_A.csv, rating_sheet_rater_B.csv
"""

from __future__ import annotations

import csv
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/ingestion")
HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
SEED = 42
PACE_SECONDS = 15  # after each uncached field (2-3 Gemini calls) so we stay under 15 calls/min
MUST_INCLUDE = ["Father Name", "Country", "District", "City", "Middle Name", "Gender", "Marital Status"]
EDGE_CASES = [
    ("CNIC/Passport/POC", "Sign-in page field (documented on manual p7)"),
    ("Father's Name", "Apostrophe variant that returned Not documented once"),
    ("Midlde Name", "Typo"),
    ("profile picture", "Lowercase variant"),
    ("What is the weather in Lahore today?", "Out of scope"),
    ("Can I pay the attestation fee with a credit card?", "Out of scope / may be undocumented"),
]


def pick_items() -> list[dict]:
    rng = random.Random(SEED)
    records = json.loads((EVAL / "field_records.json").read_text(encoding="utf-8"))
    records = records if isinstance(records, list) else records.get("fields") or records.get("records")
    by_label: dict[str, dict] = {}
    for r in records:
        by_label.setdefault(r["label"], r)
    chosen = [by_label[l] for l in MUST_INCLUDE if l in by_label]
    rest = [r for l, r in by_label.items() if l not in {c["label"] for c in chosen}]
    chosen += rng.sample(rest, max(0, 18 - len(chosen)))
    items = [{"stratum": "form_field", "label": r["label"], "section": r.get("section")} for r in chosen]

    qs = json.loads((EVAL / "explanation_test_set.json").read_text(encoding="utf-8"))["items"]
    documented = [q for q in qs if q["expected_status"] in ("Supported", "Partly")]
    undocumented = [q for q in qs if q["expected_status"] == "Not documented"]
    items += [{"stratum": "question_documented", "label": q["question"], "section": None} for q in rng.sample(documented, 10)]
    items += [{"stratum": "question_not_documented", "label": q["question"], "section": None} for q in rng.sample(undocumented, 6)]
    items += [{"stratum": "edge_case", "label": label, "section": None, "note": note} for label, note in EDGE_CASES]
    rng.shuffle(items)
    for i, item in enumerate(items, 1):
        item["item_id"] = f"E{i:02d}"
    return items


def generate(client, label: str, section: str | None, lang: str) -> dict:
    body = {"portal": "hec_attestation", "lang": lang, "fields": [{"label": label, "section": section}]}
    for attempt in range(4):
        result = client.post("/explain", json=body).json()["results"][0]
        if result["status"] != "Unavailable":
            return result
        wait = (result.get("retry_after_s") or 30) + 2
        print(f"    AI busy, waiting {wait}s (attempt {attempt + 1}/4)", flush=True)
        time.sleep(wait)
    return result


def chunk_text(conn, chunk_ids: list[str]) -> list[dict]:
    out = []
    with conn.cursor() as cur:
        for cid in chunk_ids:
            cur.execute("SELECT chunk_id, page, text FROM form_chunks WHERE chunk_id = %s", (cid,))
            row = cur.fetchone()
            if row:
                out.append({"chunk_id": row[0], "page": row[1], "text": " ".join(row[2].split())[:600]})
    return out


def main() -> None:
    from fastapi.testclient import TestClient

    import search
    from app.main import app
    from app import metrics

    client = TestClient(app)
    conn = search.get_connection()
    versions = metrics.version_info()
    items = pick_items()
    print(f"{len(items)} items, model {versions['model']}, prompt {versions['prompt_version']}", flush=True)

    sample = []
    for item in items:
        print(f"[{item['item_id']}] {item['label']!r}", flush=True)
        en = generate(client, item["label"], item["section"], "en")
        ur = generate(client, item["label"], item["section"], "ur")  # normally a cache hit
        sample.append({
            **item,
            "system_status": en["status"],
            "explanation": en["explanation"],
            "example": en["example"],
            "explanation_ur": ur["explanation"] if ur["status"] != "Unavailable" else None,
            "citations": en["citations"],
            "cited_passages": chunk_text(conn, en["citations"][:4]),
            "ai_guess": (en.get("ai_fallback") or {}).get("explanation"),
            "cached": en["cached"],
            "latency_ms": round(en["latency_ms"]),
            "model": versions["model"],
            "prompt_version": versions["prompt_version"],
        })
        if not en["cached"]:
            time.sleep(PACE_SECONDS)

    (HERE / "sample.json").write_text(json.dumps(sample, indent=2, ensure_ascii=False), encoding="utf-8")

    columns = ["item_id", "input", "form_section", "system_status", "system_explanation", "system_example",
               "cited_passages", "ai_guess_shown", "urdu_explanation",
               "status_correct", "correctness", "groundedness", "clarity", "urdu_quality", "comment"]
    for rater in ("A", "B"):
        with (HERE / f"rating_sheet_rater_{rater}.csv").open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(columns)
            for s in sample:
                passages = "\n".join(f"[{p['chunk_id']} p.{p['page']}] {p['text']}" for p in s["cited_passages"])
                w.writerow([s["item_id"], s["label"], s["section"] or "", s["system_status"], s["explanation"] or "",
                            s["example"] or "", passages, s["ai_guess"] or "", s["explanation_ur"] or "",
                            "", "", "", "", "", ""])
    unavailable = sum(s["system_status"] == "Unavailable" for s in sample)
    print(f"[ok] wrote {len(sample)} items ({unavailable} still Unavailable)", flush=True)


if __name__ == "__main__":
    main()
