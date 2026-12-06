"""FormSaathi backend — FastAPI service. See CONTRACT.md at the repo root for the
exact request/response shapes. Run with:
    uvicorn app.main:app --reload --port 8000
from the backend/ directory (with the ingestion venv active — see README.md).
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import cache, matcher, metrics
from .checklist import get_checklist
from .email_util import send_checklist_email
from .ingestion_path import INGESTION_DIR  # noqa: F401  (import has the sys.path side effect)
from .models import (
    ChecklistResponse,
    EmailChecklistRequest,
    EmailChecklistResponse,
    ExplainRequest,
    ExplainResponse,
    ExplainResult,
    MatchFieldRequest,
    MatchFieldResponse,
    Rule,
    RulesResponse,
)

load_dotenv(INGESTION_DIR / ".env")

import explain as explain_mod  # noqa: E402  (ingestion/ added to sys.path above)
import search as search_mod  # noqa: E402

metrics.install_patch()

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
APPROVED_RULES_FILE = REPO_ROOT / "rules" / "approved_rules.json"

app = FastAPI(title="FormSaathi backend")

# The companion site is served from a different origin, so the browser needs CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:8080").split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_conn():
    conn = search_mod.get_connection()
    cache.ensure_schema(conn)
    return conn


@app.post("/explain", response_model=ExplainResponse)
def explain(request: ExplainRequest) -> ExplainResponse:
    conn = _get_conn()
    versions = metrics.version_info()
    cache_version = f"{versions['model']}:{versions['prompt_version']}"
    try:
        results: list[ExplainResult] = []
        for field in request.fields:
            start = time.perf_counter()
            cached = cache.get_cached(conn, request.portal, field.label, request.lang, cache_version)
            if cached is not None:
                latency_ms = (time.perf_counter() - start) * 1000
                results.append(
                    ExplainResult(
                        label=field.label,
                        explanation=cached["explanation"],
                        example=cached["example"],
                        status=cached["status"],
                        citations=cached["citations"],
                        cached=True,
                        latency_ms=latency_ms,
                        ai_fallback=cached.get("ai_fallback"),
                    )
                )
                cache.log_request(
                    conn,
                    portal=request.portal,
                    field_label=field.label,
                    lang=request.lang,
                    cached=True,
                    status=cached["status"],
                    latency_ms=latency_ms,
                    prompt_tokens=None,
                    completion_tokens=None,
                    total_tokens=None,
                    approx_cost_usd=None,
                    **versions,
                )
                continue

            metrics.reset()
            try:
                out = explain_mod.explain_field(conn, field.label, portal=request.portal)
            except Exception as exc:
                # Log the failed model call (rubric C6/D7: errors and failure rate), then surface it as before.
                conn.rollback()
                err_usage = metrics.collect()
                cache.log_request(
                    conn,
                    portal=request.portal,
                    field_label=field.label,
                    lang=request.lang,
                    cached=False,
                    status="error",
                    latency_ms=(time.perf_counter() - start) * 1000,
                    error=f"{type(exc).__name__}: {exc}"[:500],
                    **{k: v for k, v in err_usage.items() if k != "n_llm_calls"},
                    n_llm_calls=err_usage["n_llm_calls"],
                    **versions,
                )
                raise
            usage = metrics.collect()
            latency_ms = out["latency_ms"]

            # explain_field always computes both languages in one call (see ingestion/explain.py);
            # cache both so a later request for the other language is a cache hit too.
            # "Not documented" and "Unavailable" are not cached: they are the answers most likely to be
            # wrong or to go stale (a failed call, an older prompt), and re-deriving them is cheap.
            if out["status"] not in ("Not documented", "Unavailable"):
                cache.put_cached(conn, request.portal, field.label, "en", out["explanation"], out["example"], out["status"], out["citations"], out.get("ai_fallback"), cache_version)
                cache.put_cached(conn, request.portal, field.label, "ur", out.get("explanation_ur"), out.get("example_ur"), out["status"], out["citations"], out.get("ai_fallback"), cache_version)

            if request.lang == "ur":
                explanation, example = out.get("explanation_ur"), out.get("example_ur")
            else:
                explanation, example = out["explanation"], out["example"]

            results.append(
                ExplainResult(
                    label=field.label,
                    explanation=explanation,
                    example=example,
                    status=out["status"],
                    citations=out["citations"],
                    cached=False,
                    latency_ms=latency_ms,
                    ai_fallback=out.get("ai_fallback"),
                    passages=out.get("passages"),
                    retry_after_s=out.get("retry_after_s"),
                )
            )
            cache.log_request(
                conn,
                portal=request.portal,
                field_label=field.label,
                lang=request.lang,
                cached=False,
                status=out["status"],
                latency_ms=latency_ms,
                error=out.get("error"),
                **{k: v for k, v in usage.items() if k != "n_llm_calls"},
                n_llm_calls=usage["n_llm_calls"],
                **versions,
            )
        return ExplainResponse(results=results)
    finally:
        conn.close()


@app.get("/rules/{portal}", response_model=RulesResponse)
def get_rules(portal: str) -> RulesResponse:
    import json

    if not APPROVED_RULES_FILE.exists():
        return RulesResponse(portal=portal, rules=[])
    data = json.loads(APPROVED_RULES_FILE.read_text(encoding="utf-8"))
    # rules/approved_rules.json (as produced by the rule compiler) is a single-portal
    # {"portal": "...", "rules": [...]} object, not a flat list or a dict keyed by
    # portal name — match that shape, falling back to the other two for forward
    # compatibility if the file format changes to cover multiple portals.
    if isinstance(data, dict) and "rules" in data:
        raw_rules = data["rules"] if data.get("portal") == portal else []
    elif isinstance(data, dict):
        raw_rules = data.get(portal, [])
    else:
        raw_rules = data
    portal_rules = [Rule(**r) for r in raw_rules]
    return RulesResponse(portal=portal, rules=portal_rules)


@app.get("/checklist/{portal}", response_model=ChecklistResponse)
def checklist(portal: str) -> ChecklistResponse:
    items = get_checklist(portal)
    if not items:
        raise HTTPException(status_code=404, detail=f"no checklist for portal '{portal}'")
    return ChecklistResponse(portal=portal, items=items)


@app.post("/email-checklist", response_model=EmailChecklistResponse)
def email_checklist(request: EmailChecklistRequest) -> EmailChecklistResponse:
    sent, error = send_checklist_email(request.portal, request.email)
    return EmailChecklistResponse(sent=sent, error=error)


@app.post("/match-field", response_model=MatchFieldResponse)
def match_field(request: MatchFieldRequest) -> MatchFieldResponse:
    result = matcher.match_label(request.label)
    return MatchFieldResponse(field_id=result.field_id, confidence=result.confidence, method=result.method)
