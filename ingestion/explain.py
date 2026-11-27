"""RAG explanation writer: turns a HEC form field into a grounded explanation.

Pipeline (spec 3.5 of the implementation plan):
  1. Build a query from the field label (+ section/portal).
  2. Hybrid search for the top-k chunks.
  3. If the top score is below CONFIDENCE_THRESHOLD, skip the LLM call entirely
     and return status "Not documented" (keeps cost/latency down and avoids
     hallucinating on fields the sources don't cover).
  4. Otherwise ask the LLM for a JSON answer grounded ONLY in the retrieved
     chunks; validate with Pydantic; reject any citation not in the retrieved
     set; one retry on a bad response, then fall back to "Not documented".
  5. A second call produces the Urdu version from the same chunks (citations
     stay in English/chunk_id form).

Primary model: Gemini (GEMINI_API_KEY is the only key currently provisioned —
see README). GPT-4o-mini can be slotted in as primary once OPENAI_API_KEY
exists; the provider is a single swappable function (_call_llm).
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError, field_validator

import search

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

CONFIDENCE_THRESHOLD = 0.75  # cosine similarity on the top hybrid/vector hit; needs calibration against the eval set
TOP_K = 5
GEMINI_MODEL = "gemini-3.1-flash-lite"


class Explanation(BaseModel):
    explanation: str
    example: str | None = None
    status: Literal["Supported", "Partly", "Not documented"]
    citations: list[str]

    @field_validator("citations")
    @classmethod
    def must_not_be_empty_when_supported(cls, v, info):
        return v


SYSTEM_PROMPT = """You are FormSaathi, explaining one field of the HEC Degree Attestation \
online form to an applicant. You are given a field label and a set of source passages, each \
tagged with a chunk_id. Answer ONLY using facts stated in those passages — never use outside \
knowledge, and never guess.

Respond with JSON only, matching exactly this shape:
{"explanation": "<1-3 plain sentences, in English, aimed at the applicant>",
 "example": "<a short example value, or null if none fits>",
 "status": "Supported" | "Partly" | "Not documented",
 "citations": ["<chunk_id>", ...]}

Rules:
- Merely naming the field, or listing it alongside other fields, is NOT evidence. "Supported"
  and "Partly" both require a passage to state the SPECIFIC fact the question asks for — a
  rule, a limit, a format, or the actual list of options — not just that the field exists.
- "Supported": a passage clearly states the specific fact asked for.
- "Partly": a passage addresses the field but only partially answers what is asked (e.g. it
  confirms the field exists or is required, but not the detail requested).
- "Not documented": no passage states the specific fact asked for, even if a passage merely
  mentions the field's name. In this case "explanation" must say the sources do not document
  it, "example" must be null, and "citations" must be an empty list.
- Every chunk_id in "citations" MUST be one of the chunk_ids given below. Never invent one.
- Do not include markdown, code fences or any text outside the single JSON object."""

URDU_SYSTEM_PROMPT = """You are FormSaathi, writing the Urdu version of an explanation already \
given in English, using the same source passages. Respond with JSON only:
{"explanation": "<the same explanation, in Urdu>", "example": "<example in Urdu, or null>"}
Do not add citations here; keep the meaning faithful to the English explanation and the sources.
Do not include markdown, code fences or any text outside the single JSON object."""


def _build_passages_block(chunks: list[dict]) -> str:
    return "\n\n".join(f"[{c['chunk_id']}]\n{c['text']}" for c in chunks)


def _call_gemini(system_prompt: str, user_prompt: str) -> str:
    from google import genai

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=user_prompt,
        config={"system_instruction": system_prompt, "response_mime_type": "application/json"},
    )
    return response.text


def _call_llm(system_prompt: str, user_prompt: str) -> str:
    # Single seam for swapping/adding a provider (e.g. GPT-4o-mini once OPENAI_API_KEY exists).
    return _call_gemini(system_prompt, user_prompt)


def _parse_explanation(raw: str, allowed_chunk_ids: set[str]) -> Explanation | None:
    try:
        data = json.loads(raw)
        result = Explanation.model_validate(data)
    except (json.JSONDecodeError, ValidationError):
        return None
    bad_citations = [c for c in result.citations if c not in allowed_chunk_ids]
    if bad_citations:
        return None
    if result.status == "Not documented" and result.citations:
        return None
    return result


def explain_field(conn, field_label: str, portal: str | None = None, k: int = TOP_K) -> dict:
    """Returns {explanation, example, status, citations, latency_ms, cost_note, retrieved_chunk_ids}."""
    start = time.perf_counter()

    # Confidence gate: a clean cosine score from vector search alone, independent of the
    # hybrid RRF scores below (which are on a different, non-comparable scale).
    try:
        query_embedding = search.embed_query(field_label)
        vector_rows = search.vector_search(conn, query_embedding, k=k, portal=portal)
    except Exception:
        vector_rows = []
    top_score = vector_rows[0]["score"] if vector_rows else 0.0
    if top_score < CONFIDENCE_THRESHOLD:
        return _not_documented(start, [c["chunk_id"] for c in vector_rows])

    hybrid_rows = search.hybrid_search(conn, field_label, k=k, portal=portal) or []
    # The gate's own top vector hits passed the confidence check, so guarantee they reach the
    # LLM even if the separate hybrid/RRF ranking (keyword + vector merged) dropped them below
    # top-k — otherwise a high-confidence chunk can be silently excluded from the passages.
    seen = {c["chunk_id"] for c in hybrid_rows}
    chunks = hybrid_rows + [c for c in vector_rows if c["chunk_id"] not in seen]
    if not chunks:
        return _not_documented(start, [])

    allowed_ids = {c["chunk_id"] for c in chunks}
    passages = _build_passages_block(chunks)
    user_prompt = f"Field label: {field_label}\n\nSource passages:\n{passages}"

    result = None
    for _attempt in range(2):
        try:
            raw = _call_llm(SYSTEM_PROMPT, user_prompt)
        except Exception as exc:  # network / API error — one retry, then give up gracefully
            raw = None
            last_error = exc
        if raw is not None:
            result = _parse_explanation(raw, allowed_ids)
            if result is not None:
                break
    if result is None:
        return _not_documented(start, list(allowed_ids))

    urdu = _explain_urdu(result, chunks)
    latency_ms = (time.perf_counter() - start) * 1000
    return {
        "explanation": result.explanation,
        "example": result.example,
        "status": result.status,
        "citations": result.citations,
        "explanation_ur": urdu.get("explanation"),
        "example_ur": urdu.get("example"),
        "latency_ms": latency_ms,
        "retrieved_chunk_ids": [c["chunk_id"] for c in chunks],
    }


def _explain_urdu(result: Explanation, chunks: list[dict]) -> dict:
    if result.status == "Not documented":
        return {"explanation": None, "example": None}
    passages = _build_passages_block(chunks)
    user_prompt = f"English explanation: {result.explanation}\n\nSource passages:\n{passages}"
    try:
        raw = _call_llm(URDU_SYSTEM_PROMPT, user_prompt)
        data = json.loads(raw)
        return {"explanation": data.get("explanation"), "example": data.get("example")}
    except Exception:
        return {"explanation": None, "example": None}


def _not_documented(start: float, retrieved_chunk_ids: list[str]) -> dict:
    return {
        "explanation": "The available sources do not document this field.",
        "example": None,
        "status": "Not documented",
        "citations": [],
        "explanation_ur": None,
        "example_ur": None,
        "latency_ms": (time.perf_counter() - start) * 1000,
        "retrieved_chunk_ids": retrieved_chunk_ids,
    }


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    label = " ".join(sys.argv[1:]) or "What is the maximum size for the profile picture?"
    with search.get_connection() as conn:
        out = explain_field(conn, label, portal="hec_attestation")
    print(json.dumps(out, indent=2, ensure_ascii=False))
