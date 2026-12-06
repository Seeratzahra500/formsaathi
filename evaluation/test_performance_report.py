import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from performance_report import analyse, percentile


def test_percentile_matches_known_values():
    xs = list(range(1, 101))
    assert percentile(xs, 50) == 50.5
    assert abs(percentile(xs, 95) - 95.05) < 1e-9
    assert percentile([], 50) is None
    assert percentile([7], 95) == 7


def _row(cached, status, latency, cost=None, tokens=None, model="m", pv="p"):
    return {"cached": cached, "status": status, "latency_ms": latency, "approx_cost_usd": cost,
            "total_tokens": tokens, "model": model, "prompt_version": pv}


def test_analyse_separates_cache_misses_failures_and_cost():
    rows = [
        _row(True, "Supported", 300),
        _row(True, "Supported", 400),
        _row(False, "Supported", 5000, 0.001, 2000),
        _row(False, "Partly", 7000, 0.003, 4000),
        _row(False, "Unavailable", 1500),
        _row(False, "Not documented", 1400, 0.0, 0),
    ]
    r = analyse(rows)
    assert r["requests"] == 6 and r["cache_hit_rate_pct"] == 33.3
    assert r["latency_cache_hit"]["n"] == 2 and r["latency_cache_hit"]["p50_ms"] == 350.0
    assert r["latency_cache_miss_answered"]["n"] == 3  # failed call excluded
    assert r["failure_rate_pct"] == 16.7 and r["failures"]["unavailable_ai_call_failed"] == 1
    assert r["cost_per_llm_request_usd"]["n"] == 3 and r["cost_per_llm_request_usd"]["total"] == 0.004
