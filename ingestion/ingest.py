"""FormSaathi ingestion pipeline.

Steps:
  download  fetch each source in sources.json, store it, record date, version and SHA-256
  extract   PyMuPDF text with page numbers and headings; OCR (Tesseract) only on pages with no text
  chunk     200-400 word chunks tagged with source, page and section
  embed     BGE-M3 embeddings stored in PostgreSQL + pgvector (wired in a later step)
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES_FILE = ROOT / "sources.json"
RAW_DIR = ROOT / "data" / "raw"
EXTRACTED_DIR = ROOT / "data" / "extracted"
CHUNKS_FILE = ROOT / "data" / "chunks.jsonl"
MANIFEST_FILE = ROOT / "data" / "manifest.json"

MIN_WORDS, MAX_WORDS = 200, 400


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_manifest() -> dict:
    if MANIFEST_FILE.exists():
        return json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
    return {"sources": {}}


def save_manifest(manifest: dict) -> None:
    MANIFEST_FILE.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_FILE.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")


def cmd_download() -> None:
    import requests

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    sources = json.loads(SOURCES_FILE.read_text(encoding="utf-8"))["sources"]
    manifest = load_manifest()
    for src in sources:
        if src["url"].startswith("TODO"):
            print(f"[skip] {src['id']}: URL not set in sources.json")
            continue
        resp = requests.get(src["url"], timeout=60)
        resp.raise_for_status()
        ext = "pdf" if src["kind"] == "pdf" else "html"
        path = RAW_DIR / f"{src['id']}.{ext}"
        path.write_bytes(resp.content)
        digest = sha256_of(path)
        previous = manifest["sources"].get(src["id"], {})
        changed = previous.get("sha256") not in (None, digest)
        manifest["sources"][src["id"]] = {
            "url": src["url"],
            "portal": src["portal"],
            "file": str(path.relative_to(ROOT)),
            "downloaded_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "version": previous.get("version", 1) + (1 if changed else 0),
            "sha256": digest,
            "changed_since_last_download": changed,
        }
        print(f"[ok] {src['id']} sha256={digest[:12]} changed={changed}")
    save_manifest(manifest)


def extract_pdf(path: Path) -> list[dict]:
    """Return one record per page: {page, text, method}."""
    import fitz  # PyMuPDF

    pages = []
    with fitz.open(path) as doc:
        for index, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()
            method = "text"
            if len(text.split()) < 15:  # no usable text layer: OCR the page
                text = ocr_page(page).strip()
                method = "ocr"
            pages.append({"page": index, "text": text, "method": method})
    return pages


def ocr_page(page) -> str:
    import io

    import pytesseract
    from PIL import Image

    pix = page.get_pixmap(dpi=300)
    image = Image.open(io.BytesIO(pix.tobytes("png")))
    return pytesseract.image_to_string(image)


def cmd_extract() -> None:
    EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    for source_id, meta in manifest["sources"].items():
        if meta["file"].endswith(".pdf"):
            pages = extract_pdf(ROOT / meta["file"])
        else:
            pages = extract_html(ROOT / meta["file"])
        out = EXTRACTED_DIR / f"{source_id}.json"
        out.write_text(json.dumps(pages, indent=2, ensure_ascii=False), encoding="utf-8")
        ocr_pages = sum(1 for p in pages if p["method"] == "ocr")
        print(f"[ok] {source_id}: {len(pages)} pages, {ocr_pages} via OCR")


def extract_html(path: Path) -> list[dict]:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()
    return [{"page": 1, "text": soup.get_text("\n").strip(), "method": "html"}]


def split_sections(text: str) -> list[tuple[str, str]]:
    """Split a page into (heading, body) pairs. A heading is a short line in Title Case or ending with a colon."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    sections: list[tuple[str, list[str]]] = [("", [])]
    for line in lines:
        is_heading = len(line.split()) <= 8 and (line.endswith(":") or line.istitle())
        if is_heading:
            sections.append((line.rstrip(":"), []))
        else:
            sections[-1][1].append(line)
    return [(heading, " ".join(body)) for heading, body in sections if body]


def chunk_section(body: str) -> list[str]:
    """Greedy word-window chunks of MIN_WORDS to MAX_WORDS, split on sentence boundaries."""
    sentences = re.split(r"(?<=[.!?])\s+", body)
    chunks, current = [], []
    for sentence in sentences:
        words_now = sum(len(s.split()) for s in current)
        if current and words_now + len(sentence.split()) > MAX_WORDS:
            chunks.append(" ".join(current))
            current = []
        current.append(sentence)
    if current:
        tail = " ".join(current)
        if chunks and len(tail.split()) < MIN_WORDS:
            chunks[-1] = chunks[-1] + " " + tail  # merge a short tail into the previous chunk
        else:
            chunks.append(tail)
    return chunks


def cmd_chunk() -> None:
    CHUNKS_FILE.parent.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    count = 0
    with CHUNKS_FILE.open("w", encoding="utf-8") as out:
        for source_id, meta in manifest["sources"].items():
            pages = json.loads((EXTRACTED_DIR / f"{source_id}.json").read_text(encoding="utf-8"))
            for page in pages:
                for heading, body in split_sections(page["text"]):
                    for index, text in enumerate(chunk_section(body)):
                        record = {
                            "chunk_id": f"{source_id}:p{page['page']}:{count}",
                            "source_id": source_id,
                            "portal": meta["portal"],
                            "source_version": meta["version"],
                            "source_sha256": meta["sha256"],
                            "page": page["page"],
                            "section": heading or None,
                            "text": text,
                            "word_count": len(text.split()),
                        }
                        out.write(json.dumps(record, ensure_ascii=False) + "\n")
                        count += 1
    print(f"[ok] wrote {count} chunks to {CHUNKS_FILE.relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="FormSaathi ingestion pipeline")
    parser.add_argument("step", choices=["download", "extract", "chunk"])
    args = parser.parse_args()
    {"download": cmd_download, "extract": cmd_extract, "chunk": cmd_chunk}[args.step]()


if __name__ == "__main__":
    main()
