# Rule schema

Every rule is one JSON object, per CONTRACT.md:
```json
{"field": "<field_id>", "type": "<rule type>", "value": <type-specific>, "source": "<chunk_id or manual citation>"}
```

`field` is the `field_id` from `evaluation/field_records.json` where one exists (otherwise a
short snake_case id, e.g. `passport_number`, `cnic`, which aren't on the live DOM scan yet).

## `type` values and their `value` shape

| type | `value` shape | meaning |
|---|---|---|
| `required` | `true` | the field must not be empty |
| `pattern` | a regex string | the value must fully match (checked with `re.fullmatch`) |
| `length` | `{"unit": "MB"\|"chars", "max": N}` (and/or `"min": N`) | size/length bound |
| `allowed_values` | `["a", "b", ...]` | value must be one of this list (file: allowed formats) |
| `date_range` | `{"min": "YYYY-MM-DD", "max": "YYYY-MM-DD"}` | value/date must fall in this window |
| `cross_field_equality` | `{"fields": ["field_a", "field_b"]}` | the named fields must match each other |
| `conditional_required` | `{"if_field": "...", "if_value": "...", "then_required": "..."}` | `then_required` is mandatory only when `if_field` equals `if_value` |

The interpreter in `run_functional_tests.py` implements all seven for the functional test
suite; the extension's JS checks engine should port the same semantics (see CONTRACT.md).
