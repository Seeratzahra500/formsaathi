"""Compare compiler output (draft_rules.json zero-shot vs draft_rules_fewshot.json) against
hand_written_rules.json: precision, recall, and schema-valid output rate (rubric D1-D3).

Matching is per-field, per-type (a draft rule "hits" if some hand-written rule shares its
field and type — the exact regex/limit text can differ in form while saying the same thing,
so this measures whether the compiler found the RIGHT KIND of rule for the right field,
which is what the plan's own metric list asks for: "rule precision and recall vs hand-
written rules, schema-valid output rate").
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_rules(path: str) -> list[dict]:
    data = json.loads((HERE / path).read_text(encoding="utf-8"))
    return data["rules"]


def is_schema_valid(rule: dict) -> bool:
    if "_invalid_raw" in rule:
        return False
    required_keys = {"field", "type", "value", "source"}
    return required_keys.issubset(rule.keys())


def evaluate(draft: list[dict], ground_truth: list[dict], label: str) -> dict:
    valid = [r for r in draft if is_schema_valid(r)]
    schema_valid_rate = len(valid) / len(draft) if draft else 0.0

    gt_pairs = {(r["field"], r["type"]) for r in ground_truth}
    draft_pairs = {(r["field"], r["type"]) for r in valid}

    true_positives = gt_pairs & draft_pairs
    precision = len(true_positives) / len(draft_pairs) if draft_pairs else 0.0
    recall = len(true_positives) / len(gt_pairs) if gt_pairs else 0.0

    missed = gt_pairs - draft_pairs
    extra = draft_pairs - gt_pairs

    print(f"\n--- {label} ---")
    print(f"draft rules: {len(draft)} ({len(valid)} schema-valid, {schema_valid_rate:.1%})")
    print(f"precision: {precision:.1%}  recall: {recall:.1%}")
    print(f"matched (field,type) pairs: {len(true_positives)}/{len(gt_pairs)} ground-truth pairs")
    if missed:
        print(f"missed: {sorted(missed)}")
    if extra:
        print(f"extra (not in ground truth, may still be correct): {sorted(extra)}")

    return {
        "label": label,
        "n_draft": len(draft),
        "n_schema_valid": len(valid),
        "schema_valid_rate": schema_valid_rate,
        "precision": precision,
        "recall": recall,
        "missed": sorted(f"{f}:{t}" for f, t in missed),
        "extra": sorted(f"{f}:{t}" for f, t in extra),
    }


def main() -> None:
    ground_truth = load_rules("hand_written_rules.json")
    zero_shot = load_rules("draft_rules.json")
    few_shot = load_rules("draft_rules_fewshot.json")

    results = [
        evaluate(zero_shot, ground_truth, "zero-shot"),
        evaluate(few_shot, ground_truth, "few-shot"),
    ]

    (HERE / "rule_eval_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("\n[ok] wrote rule_eval_results.json")


if __name__ == "__main__":
    main()
