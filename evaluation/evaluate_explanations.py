"""Evaluate the explanation writer against evaluation/explanation_test_set.json.

Computes, per rubric D1-D5 and the plan's section 5 table:
  - status accuracy (predicted status vs expected Supported/Not documented)
  - citation correctness (precision against the hand-labelled candidate set)
  - hallucination rate (an expected "Not documented" question answered as
    Supported/Partly, i.e. the model claimed support that isn't there)
  - latency (median, p95)
  - a same-LLM-no-retrieval baseline (plan section 5: "Same LLM with no
    retrieval"), to show what the model does without grounding

Run from the ingestion/ directory with the venv active:
    python ../evaluation/evaluate_explanations.py [--limit N]

Each call is a real Gemini request plus 1-3 DB round trips, so this can be
slow; use --limit to run a quick subset first.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ingestion"))

import explain  # noqa: E402
import search  # noqa: E402

TEST_SET = Path(__file__).resolve().parent / "explanation_test_set.json"

NO_RETRIEVAL_SYSTEM_PROMPT = """You are an assistant answering a question about a field on \
the HEC (Pakistan Higher Education Commission) Degree Attestation online form, using only your \
own general knowledge, with no reference documents provided. Respond with JSON only:
{"explanation": "<your best answer>", "status": "Supported" | "Not documented"}
Set "status" to "Not documented" only if you genuinely have no relevant knowledge to answer.
Do not include markdown, code fences or any text outside the single JSON object."""


def no_retrieval_answer(question: str) -> dict:
    """Baseline: the same LLM, same question, but with no retrieved passages at all."""
    try:
        raw = explain._call_llm(NO_RETRIEVAL_SYSTEM_PROMPT, question)
        data = json.loads(raw)
        return {"status": data.get("status", "Supported"), "explanation": data.get("explanation", "")}
    except Exception as exc:
        return {"status": "error", "explanation": str(exc)}


def citation_precision(predicted: list[str], candidates: list[str]) -> float | None:
    if not predicted:
        return None
    hits = sum(1 for c in predicted if c in candidates)
    return hits / len(predicted)


def run(items: list[dict], with_baseline: bool) -> dict:
    rag_results = []
    baseline_results = []
    latencies = []

    with search.get_connection() as conn:
        for item in items:
            start = time.perf_counter()
            out = explain.explain_field(conn, item["question"], portal="hec_attestation")
            latencies.append(time.perf_counter() - start)

            status_correct = out["status"] == item["expected_status"] or (
                item["expected_status"] == "Supported" and out["status"] == "Partly"
            )
            precision = None
            if item["expected_status"] == "Supported":
                precision = citation_precision(out["citations"], item["expected_citation_candidates"])
            hallucinated = item["expected_status"] == "Not documented" and out["status"] != "Not documented"

            rag_results.append(
                {
                    "id": item["id"],
                    "predicted_status": out["status"],
                    "expected_status": item["expected_status"],
                    "status_correct": status_correct,
                    "citation_precision": precision,
                    "hallucinated": hallucinated,
                    "citations": out["citations"],
                }
            )
            print(
                f"[{item['id']}] expected={item['expected_status']:14s} "
                f"got={out['status']:14s} {'OK' if status_correct else 'MISS'}"
                + (" HALLUCINATION" if hallucinated else "")
            )

            if with_baseline:
                baseline_out = no_retrieval_answer(item["question"])
                baseline_results.append(
                    {
                        "id": item["id"],
                        "expected_status": item["expected_status"],
                        "predicted_status": baseline_out["status"],
                        "hallucinated": item["expected_status"] == "Not documented"
                        and baseline_out["status"] not in ("Not documented", "error"),
                    }
                )

    n = len(rag_results)
    precisions = [r["citation_precision"] for r in rag_results if r["citation_precision"] is not None]
    summary = {
        "n": n,
        "status_accuracy": sum(r["status_correct"] for r in rag_results) / n,
        "mean_citation_precision": sum(precisions) / len(precisions) if precisions else None,
        "hallucination_rate": sum(r["hallucinated"] for r in rag_results) / n,
        "median_latency_ms": sorted(latencies)[n // 2] * 1000,
        "p95_latency_ms": sorted(latencies)[int(n * 0.95)] * 1000 if n > 1 else latencies[0] * 1000,
    }
    if with_baseline:
        nb = len(baseline_results)
        summary["baseline_no_retrieval"] = {
            "n": nb,
            "status_accuracy": sum(
                r["predicted_status"] == r["expected_status"] for r in baseline_results
            )
            / nb,
            "hallucination_rate": sum(r["hallucinated"] for r in baseline_results) / nb,
        }
    return {"summary": summary, "rag_results": rag_results, "baseline_results": baseline_results}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="only run the first N items (quick smoke test)")
    parser.add_argument("--no-baseline", action="store_true", help="skip the no-retrieval baseline (faster)")
    args = parser.parse_args()

    data = json.loads(TEST_SET.read_text(encoding="utf-8"))
    items = data["items"][: args.limit] if args.limit else data["items"]
    print(f"Running {len(items)} of {len(data['items'])} explanation test items (baseline={not args.no_baseline})\n")

    result = run(items, with_baseline=not args.no_baseline)

    print("\n--- summary ---")
    print(json.dumps(result["summary"], indent=2))

    out_path = Path(__file__).resolve().parent / "explanation_results.json"
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[ok] wrote {out_path.name}")


if __name__ == "__main__":
    main()
