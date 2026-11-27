"""Run functional_tests.json against approved_rules.json via interpreter.py and report
a pass rate (rubric D6 / plan section 6: "40+ functional tests... with pass rate")."""

import json
from pathlib import Path

from interpreter import check_field

HERE = Path(__file__).resolve().parent


def main() -> None:
    rules = json.loads((HERE / "approved_rules.json").read_text(encoding="utf-8"))["rules"]
    cases = json.loads((HERE / "functional_tests.json").read_text(encoding="utf-8"))["cases"]

    results = []
    for case in cases:
        context = case.get("fields", {})
        value = case.get("value") if "value" in case else context.get(case["field"])
        passed, failures = check_field(rules, case["field"], value, context)
        ok = passed == case["expected_pass"]
        results.append({"id": case["id"], "field": case["field"], "ok": ok, "passed": passed, "expected": case["expected_pass"], "failures": failures})
        status = "OK" if ok else "MISMATCH"
        print(f"[{case['id']}] {case['field']:28s} expected={case['expected_pass']!s:5s} got={passed!s:5s} {status}")
        if not ok and failures:
            print(f"        reasons: {failures}")

    n = len(results)
    correct = sum(r["ok"] for r in results)
    print(f"\nPass rate: {correct}/{n} = {correct / n:.1%}")

    out = {"n": n, "pass_rate": correct / n, "results": results}
    (HERE / "functional_test_results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("[ok] wrote functional_test_results.json")


if __name__ == "__main__":
    main()
