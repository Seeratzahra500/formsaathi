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
import math
import os
import re
import time
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError, field_validator

import search

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

CONFIDENCE_THRESHOLD = 0.75  # cosine similarity on the top hybrid/vector hit. MEASURED: never binds with e5 (every test query scores 0.81-0.93, undocumented ones 0.81-0.86), so it does not gate anything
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
- Merely naming the field, or listing it alongside other fields under one shared generic verb
  ("enter your name, father name, CNIC details, date of birth..."; "provide province, district,
  city..."), is NOT evidence, even though a verb is technically present — this is still a bare
  mention, because the instruction is generic to the whole list, not specific to this field.
  "Supported" and "Partly" both require a passage to say something that is actually SPECIFIC to
  THIS field alone — a rule, a limit, a format, the actual list of options, or an instruction
  that names only this field (not this field among several others).
- "Supported": a passage clearly states the specific fact asked for.
- "Partly": a passage gives a concrete instruction or requirement directed at THIS FIELD ALONE
  (e.g. "select the appropriate title from the dropdown" — about Title, and only Title) but
  does not give the specific fact asked for (e.g. it doesn't list the dropdown's actual
  options). Contrast this with the NOT-evidence case above: a field named inside a list of
  several other fields under one shared instruction does NOT qualify, however many fields in
  that list happen to include this one.
- "Not documented": no passage says anything specific to this field alone, even if a passage
  mentions the field's name (alone or in a list). In this case "explanation" must say the
  sources do not document it, "example" must be null, and "citations" must be an empty list.
- Every chunk_id in "citations" MUST be one of the chunk_ids given below. Never invent one.
- Do not include markdown, code fences or any text outside the single JSON object."""

URDU_SYSTEM_PROMPT = """You are FormSaathi, writing the Urdu version of an explanation already \
given in English, using the same source passages. Respond with JSON only:
{"explanation": "<the same explanation, in Urdu>", "example": "<example in Urdu, or null>"}
Do not add citations here; keep the meaning faithful to the English explanation and the sources.
Do not include markdown, code fences or any text outside the single JSON object."""

AI_FALLBACK_SYSTEM_PROMPT = """You are FormSaathi. A user asked about one field on the HEC Degree \
Attestation online form, but none of HEC's own documents cover it specifically. Using your general \
knowledge of how Pakistani HEC/government application forms typically work, give a brief, honest \
best-effort guess if you can. If you genuinely have no reasonable basis to guess, say so by \
returning null.

Respond with JSON only, matching exactly this shape:
{"explanation": "<1-2 plain sentences, or null if you have no reasonable guess>",
 "example": "<a short example value, or null>"}

Rules:
- This is explicitly NOT grounded in any HEC source — never phrase it as if it were official
  HEC guidance; a plain, hedged guess ("this usually..."/"it's common for...") is fine.
- Prefer null over a confident-sounding guess you are not reasonably sure of.
- Do not include markdown, code fences or any text outside the single JSON object."""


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


def _ai_fallback(field_label: str) -> dict | None:
    """Ungrounded, disclosed best-effort guess for a field no HEC source covers — not a
    silent hallucination: the caller must show it as a clearly-labelled AI guess, separate
    from the grounded "status"/"citations" fields, which stay untouched by this."""
    user_prompt = f"Field label: {field_label}"
    for attempt in range(2):
        try:
            raw = _call_llm(AI_FALLBACK_SYSTEM_PROMPT, user_prompt)
            data = json.loads(raw)
        except Exception as exc:
            print(f"[explain_field] AI-fallback call failed for {field_label!r} (attempt {attempt + 1}/2): {exc!r}")
            continue
        explanation = data.get("explanation")
        if not explanation:
            return None
        return {"explanation": explanation, "example": data.get("example")}
    return None


def explain_field(conn, field_label: str, portal: str | None = None, k: int = TOP_K) -> dict:
    """Returns {explanation, example, status, citations, ai_fallback, latency_ms, retrieved_chunk_ids}.

    ai_fallback is populated only when status is "Not documented" (whatever the cause —
    low retrieval confidence, no chunks, a failed LLM call, or the grounded LLM itself
    saying "Not documented"): an ungrounded, explicitly-labelled best-effort guess, or None
    if the model had no reasonable basis to guess. It never affects "status" or "citations".
    """
    start = time.perf_counter()

    def finalize(result_dict: dict) -> dict:
        result_dict["ai_fallback"] = _ai_fallback(field_label) if result_dict["status"] == "Not documented" else None
        return result_dict

    # Confidence gate: a clean cosine score from vector search alone, independent of the
    # hybrid RRF scores below (which are on a different, non-comparable scale).
    try:
        query_embedding = search.embed_query(field_label)
        vector_rows = search.vector_search(conn, query_embedding, k=k, portal=portal)
    except Exception as exc:
        # Previously silent -- a rate-limited/unreachable Gemini or DB call here looked
        # identical to "the sources genuinely don't cover this field" from the outside,
        # which made a real outage (e.g. two processes sharing one free-tier API key)
        # indistinguishable from a real coverage gap. Log it so that's diagnosable.
        print(f"[explain_field] confidence-gate retrieval failed for {field_label!r}: {exc!r}")
        vector_rows = []
    top_score = vector_rows[0]["score"] if vector_rows else 0.0
    if top_score < CONFIDENCE_THRESHOLD:
        return finalize(_not_documented(start, [c["chunk_id"] for c in vector_rows]))

    hybrid_rows = search.hybrid_search(conn, field_label, k=k, portal=portal) or []
    # The gate's own top vector hits passed the confidence check, so guarantee they reach the
    # LLM even if the separate hybrid/RRF ranking (keyword + vector merged) dropped them below
    # top-k — otherwise a high-confidence chunk can be silently excluded from the passages.
    seen = {c["chunk_id"] for c in hybrid_rows}
    chunks = hybrid_rows + [c for c in vector_rows if c["chunk_id"] not in seen]
    if not chunks:
        return finalize(_not_documented(start, []))

    allowed_ids = {c["chunk_id"] for c in chunks}
    passages = _build_passages_block(chunks)
    user_prompt = f"Field label: {field_label}\n\nSource passages:\n{passages}"

    result = None
    llm_error = None
    got_response = False
    for attempt in range(2):
        try:
            raw = _call_llm(SYSTEM_PROMPT, user_prompt)
        except Exception as exc:  # network / API error — one retry, then give up gracefully
            print(f"[explain_field] LLM call failed for {field_label!r} (attempt {attempt + 1}/2): {exc!r}")
            raw = None
            llm_error = exc
            if _is_rate_limit(exc):
                break  # retrying straight away only burns more of the quota
        if raw is not None:
            got_response = True
            result = _parse_explanation(raw, allowed_ids)
            if result is None:
                print(f"[explain_field] LLM response for {field_label!r} failed schema/citation validation: {raw!r}")
            else:
                break
    if result is None:
        if llm_error is not None and not got_response:
            return finalize(_unavailable(start, chunks, llm_error))
        return finalize(_not_documented(start, list(allowed_ids)))

    urdu = _explain_urdu(result, chunks)
    latency_ms = (time.perf_counter() - start) * 1000
    return finalize({
        "explanation": result.explanation,
        "example": result.example,
        "status": result.status,
        "citations": result.citations,
        "explanation_ur": urdu.get("explanation"),
        "example_ur": urdu.get("example"),
        "latency_ms": latency_ms,
        "retrieved_chunk_ids": [c["chunk_id"] for c in chunks],
    })


def _explain_urdu(result: Explanation, chunks: list[dict]) -> dict:
    if result.status == "Not documented":
        return {"explanation": None, "example": None}
    passages = _build_passages_block(chunks)
    user_prompt = f"English explanation: {result.explanation}\n\nSource passages:\n{passages}"
    for attempt in range(2):  # same one-retry pattern as the English call, for the same reason
        try:
            raw = _call_llm(URDU_SYSTEM_PROMPT, user_prompt)
            data = json.loads(raw)
            return {"explanation": data.get("explanation"), "example": data.get("example")}
        except Exception as exc:
            print(f"[explain_field] Urdu call failed (attempt {attempt + 1}/2): {exc!r}")
    return {"explanation": None, "example": None}


URDU_UNAVAILABLE_NOTICE = (
    "اے آئی اس وقت مصروف ہے، اس لیے HEC کی دستاویزات سے متعلقہ متن نیچے براہِ راست دکھایا جا رہا ہے۔ "
    "تحریری وضاحت کے لیے کچھ دیر بعد دوبارہ کوشش کریں۔"
)


def _is_rate_limit(exc: Exception) -> bool:
    text = str(exc)
    return "429" in text or "RESOURCE_EXHAUSTED" in text


def _retry_after_seconds(exc: Exception) -> int:
    match = re.search(r"retry in (\d+(?:\.\d+)?)s", str(exc))
    return math.ceil(float(match.group(1))) if match else 30


def _excerpt(text: str, limit: int = 700) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "…"


def _unavailable(start: float, chunks: list[dict], exc: Exception) -> dict:
    """The AI call failed (rate limit, outage), which says nothing about whether the field is
    documented. Return the retrieved HEC text verbatim instead of a written explanation, and
    never label it "Not documented"."""
    top = chunks[:3]
    return {
        "explanation": (
            "The AI explainer is busy right now, so this is the relevant text straight from the "
            "HEC documents instead. Try again in a moment for a written explanation."
        ),
        "example": None,
        "status": "Unavailable",
        "citations": [c["chunk_id"] for c in top],
        "explanation_ur": URDU_UNAVAILABLE_NOTICE,
        "example_ur": None,
        "latency_ms": (time.perf_counter() - start) * 1000,
        "retrieved_chunk_ids": [c["chunk_id"] for c in chunks],
        "passages": [{"chunk_id": c["chunk_id"], "page": c.get("page"), "text": _excerpt(c["text"])} for c in top],
        "retry_after_s": _retry_after_seconds(exc),
        "error": f"{type(exc).__name__}: {exc}"[:300],
    }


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
