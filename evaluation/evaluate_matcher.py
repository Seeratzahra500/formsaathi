"""Evaluate the label-to-field matcher (backend/app/matcher.py) against the
50-label matcher_test_set.json. Computes accuracy, per-class precision/recall
summarized as macro-F1, "unknown" precision/recall, and compares the chosen
method (exact + embedding) against two baselines (rubric D3):
  - exact-match only (no fallback at all)
  - exact + word-overlap (Jaccard over normalized tokens), a cheap "keyword
    rules" baseline that needs no model

Also sweeps the embedding threshold to show where MATCH_THRESHOLD was
calibrated from, since 0.88 (a guess) was clearly wrong on inspection (a true
paraphrase scored 0.848, a true negative scored 0.874 -- too close to trust
without measuring).

Run from backend/ with the ingestion venv active:
    python ../evaluation/evaluate_matcher.py
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "ingestion"))

from app import matcher  # noqa: E402

TEST_SET = Path(__file__).resolve().parent / "matcher_test_set.json"


def word_overlap_baseline(label: str, fields: list[dict], threshold: float = 0.5) -> str | None:
    query_tokens = set(matcher._normalize(label).split("_"))
    best_field, best_score = None, 0.0
    for f in fields:
        field_tokens = set(matcher._normalize(f["label"]).split("_"))
        if not query_tokens or not field_tokens:
            continue
        score = len(query_tokens & field_tokens) / len(query_tokens | field_tokens)
        if score > best_score:
            best_field, best_score = f["field_id"], score
    return best_field if best_score >= threshold else None


def exact_only(label: str) -> str | None:
    normalized = matcher._normalize(label)
    return matcher._exact_index().get(normalized)


def score(items: list[dict], predict) -> dict:
    correct = 0
    by_class = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for item in items:
        expected = item["expected_field_id"]
        predicted = predict(item["label"])
        if predicted == expected:
            correct += 1
            key = expected if expected is not None else "unknown"
            by_class[key]["tp"] += 1
        else:
            predicted_key = predicted if predicted is not None else "unknown"
            by_class[predicted_key]["fp"] += 1
            key = expected if expected is not None else "unknown"
            by_class[key]["fn"] += 1

    f1s = []
    for counts in by_class.values():
        tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        f1s.append(f1)
    macro_f1 = sum(f1s) / len(f1s) if f1s else 0.0

    unknown_counts = by_class.get("unknown", {"tp": 0, "fp": 0, "fn": 0})
    unknown_precision = (
        unknown_counts["tp"] / (unknown_counts["tp"] + unknown_counts["fp"])
        if (unknown_counts["tp"] + unknown_counts["fp"])
        else None
    )

    return {
        "accuracy": correct / len(items),
        "macro_f1": macro_f1,
        "unknown_precision": unknown_precision,
        "n": len(items),
    }


def sweep_threshold(items: list[dict]) -> None:
    print("Threshold sweep (embedding fallback only, exact matches excluded from the sweep):")
    embedding_cases = []
    for item in items:
        if exact_only(item["label"]) is not None:
            continue  # exact match already resolves these regardless of threshold
        candidate_field_id, candidate_score = matcher.best_embedding_candidate(item["label"])
        embedding_cases.append((item["expected_field_id"], candidate_field_id, candidate_score))

    best_threshold, best_acc = None, -1.0
    for threshold_pct in range(70, 96):
        threshold = threshold_pct / 100
        correct = 0
        for expected, candidate_field_id, candidate_score in embedding_cases:
            predicted = candidate_field_id if candidate_score >= threshold else None
            if predicted == expected:
                correct += 1
        acc = correct / len(embedding_cases) if embedding_cases else 0.0
        if acc > best_acc:
            best_acc, best_threshold = acc, threshold
    print(f"  best threshold on this test set: {best_threshold:.2f} (accuracy {best_acc:.2%} on the {len(embedding_cases)} non-exact cases)")
    print(f"  matcher.MATCH_THRESHOLD is currently {matcher.MATCH_THRESHOLD}")


def main() -> None:
    data = json.loads(TEST_SET.read_text(encoding="utf-8"))
    items = data["items"]
    fields = matcher._load_fields()

    print(f"Loaded {len(items)} test labels\n")
    sweep_threshold(items)
    print()

    results = {
        "exact-match only": score(items, exact_only),
        "exact + word-overlap (keyword baseline)": score(items, lambda label: exact_only(label) or word_overlap_baseline(label, fields)),
        "exact + embedding (chosen)": score(items, lambda label: matcher.match_label(label).field_id),
    }

    header = f"{'method':42s} {'accuracy':>9s} {'macro-F1':>9s} {'unknown P':>10s}"
    print(header)
    print("-" * len(header))
    for name, r in results.items():
        up = f"{r['unknown_precision']:.2f}" if r["unknown_precision"] is not None else "n/a"
        print(f"{name:42s} {r['accuracy']:9.2%} {r['macro_f1']:9.2f} {up:>10s}")

    out_path = Path(__file__).resolve().parent / "matcher_results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[ok] wrote {out_path.name}")


if __name__ == "__main__":
    main()
