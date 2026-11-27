"""Coverage % from field_records.json, overall and per tab/status — the number that
goes to the supervisor per the implementation plan ('Field records and coverage
matrix... coverage % from the manual alone and with the web pages').
"""

import json
from collections import Counter
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "field_records.json"


def main() -> None:
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    fields = data["fields"]
    n = len(fields)

    overall = Counter(f["coverage_status"] for f in fields)
    print(f"Total fields recorded: {n}")
    for status in ("Supported", "Partly", "Not documented"):
        count = overall.get(status, 0)
        print(f"  {status:16s} {count:3d}  ({count / n:.0%})")

    print("\nBy tab:")
    tabs = sorted({f["tab"] for f in fields})
    for tab in tabs:
        tab_fields = [f for f in fields if f["tab"] == tab]
        tab_counts = Counter(f["coverage_status"] for f in tab_fields)
        supported_pct = tab_counts.get("Supported", 0) / len(tab_fields)
        dom_confirmed = sum(1 for f in tab_fields if f["dom_confirmed"])
        print(
            f"  {tab:28s} {len(tab_fields):3d} fields, "
            f"{supported_pct:.0%} supported, "
            f"{dom_confirmed}/{len(tab_fields)} DOM-confirmed"
        )

    print("\nOpen items:")
    for item in data["open_items"]:
        print(f"  - {item}")


if __name__ == "__main__":
    main()
