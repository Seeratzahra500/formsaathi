"""Inter-rater agreement for the human evaluation (rubric D6).

    python3 agreement.py rating_sheet_rater_A.csv rating_sheet_rater_B.csv

Writes human_eval_results.json next to this file and prints a markdown table.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent

# criterion -> (categories in order, weighted?)
CRITERIA = {
    "status_correct": (["Y", "N"], False),
    "correctness": (["0", "1", "2"], True),
    "groundedness": (["0", "1", "2"], True),
    "clarity": (["1", "2", "3", "4", "5"], True),
    "urdu_quality": (["1", "2", "3", "4", "5"], True),
}


def cohens_kappa(a: list[str], b: list[str], categories: list[str], weighted: bool) -> float | None:
    """Cohen's kappa; quadratic-weighted when `weighted` (for ordinal scales). None if undefined."""
    n = len(a)
    if n == 0:
        return None
    k = len(categories)
    idx = {c: i for i, c in enumerate(categories)}
    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[idx[x]][idx[y]] += 1 / n
    row = [sum(obs[i]) for i in range(k)]
    col = [sum(obs[i][j] for i in range(k)) for j in range(k)]

    def w(i: int, j: int) -> float:  # disagreement weight
        if not weighted:
            return 0.0 if i == j else 1.0
        return ((i - j) / (k - 1)) ** 2 if k > 1 else 0.0

    observed = sum(w(i, j) * obs[i][j] for i in range(k) for j in range(k))
    expected = sum(w(i, j) * row[i] * col[j] for i in range(k) for j in range(k))
    if expected == 0:
        return None  # both raters used a single category: kappa is undefined
    return 1 - observed / expected


def landis_koch(kappa: float | None) -> str:
    if kappa is None:
        return "undefined"
    for limit, name in [(0.0, "poor"), (0.2, "slight"), (0.4, "fair"), (0.6, "moderate"), (0.8, "substantial")]:
        if kappa <= limit:
            return name
    return "almost perfect"


def read_sheet(path: Path) -> dict[str, dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        return {row["item_id"].strip(): row for row in csv.DictReader(f) if row.get("item_id", "").strip()}


def clean(value: str | None) -> str | None:
    v = (value or "").strip().upper() if value is not None else ""
    if v in ("", "N/A", "NA"):
        return None
    # "2.0" -> "2"
    try:
        return str(int(float(v)))
    except ValueError:
        return v


def compare(sheet_a: dict, sheet_b: dict) -> dict:
    common = sorted(set(sheet_a) & set(sheet_b))
    out = {"items_in_both_sheets": len(common), "criteria": {}}
    for crit, (cats, weighted) in CRITERIA.items():
        pairs = []
        for item in common:
            x, y = clean(sheet_a[item].get(crit)), clean(sheet_b[item].get(crit))
            if x in cats and y in cats:
                pairs.append((item, x, y))
        a, b = [p[1] for p in pairs], [p[2] for p in pairs]
        kappa = cohens_kappa(a, b, cats, weighted)
        out["criteria"][crit] = {
            "n_rated_by_both": len(pairs),
            "percent_agreement": round(100 * sum(x == y for x, y in zip(a, b)) / len(pairs), 1) if pairs else None,
            "cohens_kappa": None if kappa is None else round(kappa, 3),
            "kappa_type": "quadratic-weighted" if weighted else "unweighted",
            "interpretation": landis_koch(kappa),
            "percent_within_one_point": (
                round(100 * sum(abs(int(x) - int(y)) <= 1 for x, y in zip(a, b)) / len(pairs), 1) if pairs and weighted else None
            ),
            "mean_rater_A": round(sum(map(int, a)) / len(a), 2) if pairs and weighted else None,
            "mean_rater_B": round(sum(map(int, b)) / len(b), 2) if pairs and weighted else None,
            "label_counts_A": dict(Counter(a)),
            "label_counts_B": dict(Counter(b)),
            "disagreements": [{"item_id": i, "rater_A": x, "rater_B": y} for i, x, y in pairs if x != y],
        }
    return out


def markdown(result: dict) -> str:
    lines = [
        f"Items rated by both raters: {result['items_in_both_sheets']}",
        "",
        "| Criterion | n | % exact | % within 1 point | Cohen's kappa | Interpretation |",
        "|---|---|---|---|---|---|",
    ]
    for crit, r in result["criteria"].items():
        k = "n/a" if r["cohens_kappa"] is None else f"{r['cohens_kappa']} ({r['kappa_type']})"
        pct = "n/a" if r["percent_agreement"] is None else f"{r['percent_agreement']}%"
        w1 = "n/a" if r["percent_within_one_point"] is None else f"{r['percent_within_one_point']}%"
        lines.append(f"| {crit} | {r['n_rated_by_both']} | {pct} | {w1} | {k} | {r['interpretation']} |")
    return "\n".join(lines)


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    result = compare(read_sheet(Path(sys.argv[1])), read_sheet(Path(sys.argv[2])))
    (HERE / "human_eval_results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(markdown(result))
    print(f"\n[ok] wrote {HERE / 'human_eval_results.json'}")


if __name__ == "__main__":
    main()
