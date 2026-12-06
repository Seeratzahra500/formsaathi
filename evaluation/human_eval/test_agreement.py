import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from agreement import cohens_kappa, compare, landis_koch

YN = ["Y", "N"]


def test_known_two_by_two_example():
    # 20 YY, 5 YN, 10 NY, 15 NN: observed 0.70, expected 0.50, kappa 0.40
    a = ["Y"] * 25 + ["N"] * 25
    b = ["Y"] * 20 + ["N"] * 5 + ["Y"] * 10 + ["N"] * 15
    assert abs(cohens_kappa(a, b, YN, False) - 0.4) < 1e-9


def test_perfect_and_opposite_agreement():
    a = ["Y", "N", "Y", "N"]
    assert cohens_kappa(a, a, YN, False) == 1.0
    assert cohens_kappa(a, ["N", "Y", "N", "Y"], YN, False) == -1.0


def test_single_category_is_undefined():
    assert cohens_kappa(["Y", "Y"], ["Y", "Y"], YN, False) is None


def test_weighted_kappa_penalises_far_disagreement_more():
    cats = ["1", "2", "3", "4", "5"]
    base = ["1", "2", "3", "4", "5", "3"]
    near = ["2", "2", "3", "4", "4", "3"]  # off by one
    far = ["5", "2", "3", "4", "1", "3"]  # off by four
    assert cohens_kappa(base, near, cats, True) > cohens_kappa(base, far, cats, True)


def test_compare_skips_na_and_reports_disagreements():
    sheet_a = {"E01": {"status_correct": "Y", "correctness": "2"}, "E02": {"status_correct": "N", "correctness": "N/A"}}
    sheet_b = {"E01": {"status_correct": "Y", "correctness": "1"}, "E02": {"status_correct": "Y", "correctness": ""}}
    r = compare(sheet_a, sheet_b)["criteria"]
    assert r["correctness"]["n_rated_by_both"] == 1
    assert r["status_correct"]["percent_agreement"] == 50.0
    assert r["status_correct"]["disagreements"] == [{"item_id": "E02", "rater_A": "N", "rater_B": "Y"}]


def test_landis_koch_bands():
    assert landis_koch(0.85) == "almost perfect" and landis_koch(0.5) == "moderate" and landis_koch(None) == "undefined"
