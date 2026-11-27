"""Reference rule interpreter (Python) for the JSON rule schema in SCHEMA.md.

This is the specification the extension's JS checks engine should port — same seven
rule types, same semantics. Pure code, no AI at runtime (per the plan: "the LLM only
drafts rules offline; checks always run as code").
"""

from __future__ import annotations

import re
from datetime import date, datetime


def _to_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def check_rule(rule: dict, value, context: dict | None = None) -> tuple[bool, str]:
    """Returns (passed, reason). `value` is the single field's candidate value (or None
    for conditional/cross-field rules, which read from `context` instead)."""
    context = context or {}
    rtype = rule["type"]
    rvalue = rule["value"]

    if rtype == "required":
        passed = value not in (None, "", {})
        return passed, "value is empty" if not passed else "ok"

    if rtype == "pattern":
        if value in (None, ""):
            return False, "value is empty"
        passed = bool(re.fullmatch(rvalue, str(value)))
        return passed, f"does not match pattern {rvalue!r}" if not passed else "ok"

    if rtype == "length":
        if value in (None, ""):
            return False, "value is empty"
        if rvalue.get("unit") == "MB":
            size = value.get("size_mb") if isinstance(value, dict) else value
            fmt = value.get("format") if isinstance(value, dict) else None
            ok = size is not None and size <= rvalue.get("max", float("inf")) and size >= rvalue.get("min", 0)
            if not ok:
                return False, f"size {size}MB outside allowed range"
            return True, "ok"
        length = len(str(value))
        ok = length <= rvalue.get("max", float("inf")) and length >= rvalue.get("min", 0)
        return ok, "ok" if ok else f"length {length} outside allowed range"

    if rtype == "allowed_values":
        if isinstance(value, dict) and "format" in value:
            value = value["format"]
        passed = value in rvalue
        return passed, "ok" if passed else f"{value!r} not in {rvalue}"

    if rtype == "date_range":
        if value in (None, ""):
            return False, "value is empty"
        try:
            d = _to_date(str(value))
        except ValueError:
            return False, "not a valid date"
        ok = _to_date(rvalue["min"]) <= d <= _to_date(rvalue["max"])
        return ok, "ok" if ok else f"date outside {rvalue['min']}..{rvalue['max']}"

    if rtype == "conditional_required":
        if_field, if_value, then_required = rvalue["if_field"], rvalue["if_value"], rvalue["then_required"]
        if context.get(if_field) != if_value:
            return True, "condition not triggered"
        passed = bool(context.get(then_required))
        return passed, "ok" if passed else f"{then_required} is required when {if_field} = {if_value}"

    if rtype == "cross_field_equality":
        fields = rvalue["fields"]
        values = [context.get(f) for f in fields]
        passed = len(set(values)) <= 1
        return passed, "ok" if passed else f"{fields} do not match"

    raise ValueError(f"unknown rule type: {rtype}")


def check_field(rules: list[dict], field_id: str, value, context: dict | None = None) -> tuple[bool, list[str]]:
    """Run every rule for `field_id` against `value`/`context`; pass iff all pass."""
    field_rules = [r for r in rules if r["field"] == field_id]
    failures = []
    for rule in field_rules:
        passed, reason = check_rule(rule, value, context)
        if not passed:
            failures.append(f"[{rule['type']}] {reason}")
    return (len(failures) == 0), failures
