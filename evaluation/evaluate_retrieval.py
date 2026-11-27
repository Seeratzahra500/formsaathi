"""Evaluate retrieval against evaluation/retrieval_test_set.json.

Computes Recall@3, Recall@5, MRR and nDCG@5 for keyword-only, vector-only and hybrid
search, so the three can be compared as the assignment's baseline/alternative
requirement (rubric D3). Run from the ingestion/ directory (or anywhere with it on
sys.path) with the venv active:

    python ../evaluation/evaluate_retrieval.py
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ingestion"))

import search  # noqa: E402

TEST_SET = Path(__file__).resolve().parent / "retrieval_test_set.json"
K_VALUES = (3, 5)


def recall_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int) -> float:
    top_k = set(retrieved_ids[:k])
    return 1.0 if top_k & relevant_ids else 0.0


def reciprocal_rank(retrieved_ids: list[str], relevant_ids: set[str]) -> float:
    for rank, chunk_id in enumerate(retrieved_ids, start=1):
        if chunk_id in relevant_ids:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int) -> float:
    dcg = sum(
        1.0 / math.log2(rank + 1)
        for rank, chunk_id in enumerate(retrieved_ids[:k], start=1)
        if chunk_id in relevant_ids
    )
    ideal_hits = min(len(relevant_ids), k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0 else 0.0


def run_method(conn, name: str, search_fn, items: list[dict]) -> dict:
    per_query = []
    latencies = []
    for item in items:
        relevant = set(item["relevant_chunk_ids"])
        start = time.perf_counter()
        try:
            results = search_fn(conn, item["question"], k=5)
        except Exception as exc:
            print(f"[warn] {name} failed on {item['id']!r}: {exc}")
            results = []
        latencies.append(time.perf_counter() - start)
        retrieved_ids = [r["chunk_id"] for r in results]
        per_query.append(
            {
                "id": item["id"],
                "recall@3": recall_at_k(retrieved_ids, relevant, 3),
                "recall@5": recall_at_k(retrieved_ids, relevant, 5),
                "rr": reciprocal_rank(retrieved_ids, relevant),
                "ndcg@5": ndcg_at_k(retrieved_ids, relevant, 5),
                "hit": bool(set(retrieved_ids) & relevant),
            }
        )
    n = len(per_query)
    summary = {
        "method": name,
        "n": n,
        "recall@3": sum(r["recall@3"] for r in per_query) / n,
        "recall@5": sum(r["recall@5"] for r in per_query) / n,
        "mrr": sum(r["rr"] for r in per_query) / n,
        "ndcg@5": sum(r["ndcg@5"] for r in per_query) / n,
        "median_latency_ms": sorted(latencies)[n // 2] * 1000,
        "misses": [r["id"] for r in per_query if not r["hit"]],
    }
    return summary


def vector_only(conn, query: str, k: int = 5):
    embedding = search.embed_query(query)
    return search.vector_search(conn, embedding, k=k)


def main() -> None:
    data = json.loads(TEST_SET.read_text(encoding="utf-8"))
    items = data["items"]
    print(f"Loaded {len(items)} test questions from {TEST_SET.name}")

    methods = {
        "keyword (BM25-style)": lambda conn, q, k=5: search.keyword_search(conn, q, k=k),
        "hybrid (RRF)": lambda conn, q, k=5: search.hybrid_search(conn, q, k=k),
    }
    try:
        search.embed_query("warmup")
        methods["vector only"] = vector_only
    except Exception as exc:
        print(f"[note] skipping vector-only method: embedding model not ready ({exc})")

    results = []
    with search.get_connection() as conn:
        for name, fn in methods.items():
            summary = run_method(conn, name, fn, items)
            results.append(summary)

    print()
    header = f"{'method':24s} {'recall@3':>9s} {'recall@5':>9s} {'mrr':>6s} {'ndcg@5':>7s} {'median ms':>10s}"
    print(header)
    print("-" * len(header))
    for s in results:
        print(
            f"{s['method']:24s} {s['recall@3']:9.2f} {s['recall@5']:9.2f} "
            f"{s['mrr']:6.2f} {s['ndcg@5']:7.2f} {s['median_latency_ms']:10.1f}"
        )
        if s["misses"]:
            print(f"  misses: {', '.join(s['misses'])}")

    out_path = Path(__file__).resolve().parent / "retrieval_results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[ok] wrote {out_path.name}")


if __name__ == "__main__":
    main()
