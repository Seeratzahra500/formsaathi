"""Manual-to-rules compiler (plan spec 3.6): LLM reads retrieved source passages for a
field and proposes validation rules in the JSON schema (SCHEMA.md). Offline process —
output is a draft for human approval, never served directly (see CONTRACT.md).

Compares zero-shot vs few-shot prompting (rubric B5/D3 technical alternative) over the
same fields hand_written_rules.json covers, for a direct, fair comparison. Reuses the
working Gemini setup from ingestion/explain.py (same model, same call pattern).

Run from this directory with the ingestion venv active:
    ../ingestion/.venv/Scripts/python.exe compile_rules.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "ingestion"))

from dotenv import load_dotenv  # noqa: E402

import search  # noqa: E402

load_dotenv(ROOT / "ingestion" / ".env")

GEMINI_MODEL = "gemini-3.1-flash-lite"  # same model verified working in ingestion/explain.py

# field_id -> a natural-language query used to retrieve its source passages (mirrors how
# the explanation writer queries; same field_ids as hand_written_rules.json for a fair,
# directly-comparable evaluation).
FIELDS_TO_COMPILE = {
    "profile_picture": "What are the size and format requirements for the profile picture?",
    "first_name": "Is First Name required and what should it match?",
    "last_name": "Is Last Name required and what should it match?",
    "date_of_birth": "Is Date of Birth required?",
    "father_name": "Is Father Name required?",
    "passport_number": "What format should the passport number be entered in?",
    "cnic": "When is CNIC required instead of passport?",
    "education_system": "What are the allowed options for Education System?",
    "mode_of_attestation": "What are the allowed modes of attestation?",
    "document_counts": "What format should the document count be entered in?",
    "duplicate_degree_flag": "What is required when applying for duplicate degree attestation?",
    "legacy_stamp_number": "What date range qualifies someone as a legacy user?",
    "qualification_level": "What prior degree is required before adding a PGD or Doctorate degree?",
    "degree_start_date": "Is the degree Start Date required?",
    "degree_end_date": "Is the degree End Date required?",
    "name_on_degree": "Is Name on Degree required?",
}

RULE_TYPES = [
    "required", "pattern", "length", "allowed_values",
    "date_range", "cross_field_equality", "conditional_required",
]

ZERO_SHOT_PROMPT = f"""You read source passages about one field on the HEC Degree Attestation \
online form and extract any CONCRETE validation rule they state — a required flag, a regex-\
expressible format, a size/length limit, an allowed-values list, a date range, or a \
conditional requirement. Do not invent a rule the passages don't state.

Respond with JSON only, either a single rule object or a JSON array of rule objects if more \
than one rule applies, using exactly this shape:
{{"field": "<field_id>", "type": "{"|".join(RULE_TYPES)}", "value": <type-specific>, "source": "<chunk_id>"}}

value shapes: required -> true; pattern -> a regex string; length -> {{"unit": "MB"|"chars", "max": N}}; \
allowed_values -> ["a","b",...]; date_range -> {{"min": "YYYY-MM-DD", "max": "YYYY-MM-DD"}}; \
conditional_required -> {{"if_field": "...", "if_value": "...", "then_required": "..."}}.

If no passage states a concrete rule for this field, respond with exactly: null

Do not include markdown, code fences, or any text outside the JSON."""

FEW_SHOT_PROMPT = (
    ZERO_SHOT_PROMPT
    + """

Examples:

Field: profile_picture
Passages:
[ex1] Profile Picture - Upload any formal picture. It should not exceed the size limit of 15MB. Only PNG, JPG are allowed.
Output: [{"field": "profile_picture", "type": "length", "value": {"unit": "MB", "max": 15}, "source": "ex1"}, {"field": "profile_picture", "type": "allowed_values", "value": ["PNG", "JPG"], "source": "ex1"}]

Field: middle_name
Passages:
[ex2] Middle Name is shown on screen as an optional field.
Output: null

Field: passport_number
Passages:
[ex3] Enter only digits part of passport e.g. 783296.
Output: {"field": "passport_number", "type": "pattern", "value": "^[0-9]+$", "source": "ex3"}"""
)


def _call_gemini(system_prompt: str, user_prompt: str) -> str:
    from google import genai

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=user_prompt,
        config={"system_instruction": system_prompt, "response_mime_type": "application/json"},
    )
    return response.text


def compile_rule(conn, field_id: str, query: str, few_shot: bool) -> list[dict]:
    chunks = search.hybrid_search(conn, query, k=5, portal="hec_attestation")
    if not chunks:
        return []
    passages = "\n\n".join(f"[{c['chunk_id']}]\n{c['text']}" for c in chunks)
    user_prompt = f"Field: {field_id}\nPassages:\n{passages}"
    system_prompt = FEW_SHOT_PROMPT if few_shot else ZERO_SHOT_PROMPT
    try:
        raw = _call_gemini(system_prompt, user_prompt)
    except Exception as exc:
        print(f"  [error] {field_id}: {exc}")
        return []
    raw = raw.strip()
    if raw.lower() == "null":
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        print(f"  [schema-invalid] {field_id}: {raw[:200]!r}")
        return [{"_invalid_raw": raw, "field": field_id}]
    rules = data if isinstance(data, list) else [data]
    for r in rules:
        if isinstance(r, dict):
            r.setdefault("field", field_id)
    return rules


def main() -> None:
    draft_zero_shot = []
    draft_few_shot = []
    with search.get_connection() as conn:
        for field_id, query in FIELDS_TO_COMPILE.items():
            print(f"compiling {field_id} (zero-shot)...")
            draft_zero_shot.extend(compile_rule(conn, field_id, query, few_shot=False))
            print(f"compiling {field_id} (few-shot)...")
            draft_few_shot.extend(compile_rule(conn, field_id, query, few_shot=True))

    (HERE / "draft_rules.json").write_text(
        json.dumps({"_readme": "Zero-shot compiler output, draft/unreviewed.", "rules": draft_zero_shot}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (HERE / "draft_rules_fewshot.json").write_text(
        json.dumps({"_readme": "Few-shot compiler output, draft/unreviewed.", "rules": draft_few_shot}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"\n[ok] wrote {len(draft_zero_shot)} zero-shot rules, {len(draft_few_shot)} few-shot rules")


if __name__ == "__main__":
    main()
