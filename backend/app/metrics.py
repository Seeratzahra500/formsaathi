"""Captures Gemini token usage per call without modifying ingestion/explain.py.

explain.py's explain_field() doesn't expose token counts (it only returns the
finished explanation), so install_patch() replaces its internal _call_gemini with
an equivalent that also records usage_metadata, keyed per-thread so concurrent
requests (FastAPI runs sync endpoints in a thread pool) don't cross-contaminate
each other's counters. Call reset() before an explain_field() call and
collect() after it to get that call's token totals.

Pricing is an estimate (gemini-3.1-flash-lite is new enough that published
per-token pricing wasn't available while writing this); APPROX_* constants are
clearly separated so they're easy to correct once real pricing is known.
"""

from __future__ import annotations

import hashlib
import os
import threading
import time

from . import ingestion_path  # noqa: F401  (adds ingestion/ to sys.path)
import explain as explain_mod

_local = threading.local()

# Google's published gemini-3.1-flash-lite standard-tier rate (ai.google.dev/pricing,
# checked 2026-11-28): $0.25 / 1M input tokens, $1.50 / 1M output tokens (text).
# Cached input is $0.025 / 1M -- not modeled separately here since our own
# explain_cache already skips the LLM call entirely on a hit, which is cheaper still.
APPROX_USD_PER_1K_PROMPT_TOKENS = 0.00025
APPROX_USD_PER_1K_COMPLETION_TOKENS = 0.0015


def version_info() -> dict:
    """Model and prompt versions to stamp on every request log row.

    prompt_version is a short hash of the three system prompts, so it changes
    automatically whenever any prompt is edited (no manual version bump to forget).
    """
    from ingest import EMBED_MODEL  # ingestion/ is on sys.path via ingestion_path

    prompts = "\x00".join(
        [explain_mod.SYSTEM_PROMPT, explain_mod.URDU_SYSTEM_PROMPT, explain_mod.AI_FALLBACK_SYSTEM_PROMPT]
    )
    return {
        "model": explain_mod.GEMINI_MODEL,
        "prompt_version": hashlib.sha256(prompts.encode("utf-8")).hexdigest()[:8],
        "embed_model": EMBED_MODEL,
    }


def reset() -> None:
    _local.calls = []


def collect() -> dict:
    calls = getattr(_local, "calls", [])
    prompt = sum(c["prompt_tokens"] or 0 for c in calls)
    completion = sum(c["completion_tokens"] or 0 for c in calls)
    total = sum(c["total_tokens"] or 0 for c in calls)
    cost = (prompt / 1000) * APPROX_USD_PER_1K_PROMPT_TOKENS + (completion / 1000) * APPROX_USD_PER_1K_COMPLETION_TOKENS
    return {
        "prompt_tokens": prompt or None,
        "completion_tokens": completion or None,
        "total_tokens": total or None,
        "approx_cost_usd": round(cost, 8) if calls else None,
        "n_llm_calls": len(calls),
    }


def _call_gemini_with_metrics(system_prompt: str, user_prompt: str) -> str:
    from google import genai

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    t0 = time.perf_counter()
    response = client.models.generate_content(
        model=explain_mod.GEMINI_MODEL,
        contents=user_prompt,
        config={"system_instruction": system_prompt, "response_mime_type": "application/json"},
    )
    call_latency_ms = (time.perf_counter() - t0) * 1000

    usage = getattr(response, "usage_metadata", None)
    entry = {
        "prompt_tokens": getattr(usage, "prompt_token_count", None) if usage else None,
        "completion_tokens": getattr(usage, "candidates_token_count", None) if usage else None,
        "total_tokens": getattr(usage, "total_token_count", None) if usage else None,
        "call_latency_ms": call_latency_ms,
    }
    if not hasattr(_local, "calls"):
        _local.calls = []
    _local.calls.append(entry)
    return response.text


_patched = False


def install_patch() -> None:
    """Idempotent: swaps explain._call_gemini for the metrics-capturing version."""
    global _patched
    if not _patched:
        explain_mod._call_gemini = _call_gemini_with_metrics
        _patched = True
