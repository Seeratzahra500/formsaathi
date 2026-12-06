"""Latency, cost and failure report from the backend's request log (rubric D7).

    python3 evaluation/performance_report.py [--since 2026-12-01]

Reads `explain_logs` (written by backend/app/cache.py for every /explain request) using DATABASE_URL
from the environment or the repo's .env. Writes evaluation/performance_results.json and prints a table.
Only rows with a recorded model/prompt version are used by default (the version columns were added
with the observability change), so the numbers describe the current pipeline.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv is only a convenience here
    load_dotenv = None

ROOT = Path(__file__).resolve().parent.parent


def percentile(values: list[float], p: float) -> float | None:
    """Linear-interpolated percentile (the same definition as numpy's default)."""
    if not values:
        return None
    xs = sorted(values)
    k = (len(xs) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def summarise(values: list[float]) -> dict:
    return {
        "n": len(values),
        "p50_ms": round(percentile(values, 50), 1) if values else None,
        "p95_ms": round(percentile(values, 95), 1) if values else None,
        "mean_ms": round(statistics.fmean(values), 1) if values else None,
        "max_ms": round(max(values), 1) if values else None,
    }


def analyse(rows: list[dict]) -> dict:
    cached = [r for r in rows if r["cached"]]
    live = [r for r in rows if not r["cached"]]
    ok_live = [r for r in live if r["status"] not in ("Unavailable", "error")]
    failed = [r for r in rows if r["status"] in ("Unavailable", "error")]
    llm = [r for r in live if r["approx_cost_usd"] is not None]
    costs = [r["approx_cost_usd"] for r in llm]
    return {
        "requests": len(rows),
        "cache_hit_rate_pct": round(100 * len(cached) / len(rows), 1) if rows else None,
        "latency_cache_hit": summarise([r["latency_ms"] for r in cached]),
        "latency_cache_miss_answered": summarise([r["latency_ms"] for r in ok_live]),
        "latency_all_requests": summarise([r["latency_ms"] for r in rows]),
        "cost_per_llm_request_usd": {
            "n": len(costs),
            "mean": round(statistics.fmean(costs), 6) if costs else None,
            "p95": round(percentile(costs, 95), 6) if costs else None,
            "total": round(sum(costs), 6),
        },
        "tokens_per_llm_request_mean": round(statistics.fmean(r["total_tokens"] for r in llm if r["total_tokens"]), 0) if llm else None,
        "cost_per_request_all_usd": round(sum(costs) / len(rows), 6) if rows else None,
        "failure_rate_pct": round(100 * len(failed) / len(rows), 1) if rows else None,
        "failures": {
            "unavailable_ai_call_failed": sum(r["status"] == "Unavailable" for r in rows),
            "error_exception": sum(r["status"] == "error" for r in rows),
        },
        "answer_status_counts": {s: sum(r["status"] == s for r in rows) for s in sorted({r["status"] for r in rows})},
        "not_documented_rate_pct_uncached": round(100 * sum(r["status"] == "Not documented" for r in live) / len(live), 1) if live else None,
        "models": sorted({r["model"] for r in rows if r["model"]}),
        "prompt_versions": sorted({r["prompt_version"] for r in rows if r["prompt_version"]}),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", help="only rows created on/after this date (YYYY-MM-DD)")
    ap.add_argument("--all-versions", action="store_true", help="include old rows without model/prompt version")
    args = ap.parse_args()
    if load_dotenv:
        load_dotenv(ROOT / ".env")
    import psycopg  # imported here so the helpers above can be tested without a database driver

    where, params = [], []
    if not args.all_versions:
        where.append("model IS NOT NULL")
    if args.since:
        where.append("created_at >= %s")
        params.append(args.since)
    sql = ("SELECT created_at, cached, status, latency_ms, prompt_tokens, completion_tokens, total_tokens, "
           "approx_cost_usd, model, prompt_version FROM explain_logs"
           + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    result = analyse(rows)
    result["window"] = {
        "first": str(rows[0]["created_at"]) if rows else None,
        "last": str(rows[-1]["created_at"]) if rows else None,
        "filter": {"since": args.since, "only_versioned_rows": not args.all_versions},
        "note": "Development and pilot-test traffic, not production load.",
    }
    out = Path(__file__).resolve().parent / "performance_results.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    print(f"\n[ok] wrote {out}")


if __name__ == "__main__":
    main()
