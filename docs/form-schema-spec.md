# FormSaathi Schema & Validation Specification

## 1. Overview
This specification defines the JSON schema structure, field validation rules, conditional visibility logic, and localization bindings used across FormSaathi templates.

## 2. Core Field Types
- `text`: Single-line alphanumeric string input with optional regex pattern matching.
- `textarea`: Multi-line rich or plain text block with character counter limits.
- `number`: Numeric input supporting integer and decimal precision constraints.
- `email`: RFC-5322 compliant email address with domain typo suggestions.
- `phone`: E.164 international phone number with country dial code selector.
- `date`: ISO-8601 date picker supporting min/max boundary offsets.
- `select`: Single-choice dropdown with searchable option filtering.
- `multiselect`: Tag-based multi-choice selector with max selection caps.
- `radio`: Exclusive choice group rendered inline or stacked.
- `checkbox`: Boolean consent toggle or multi-option checklist.
- `file`: Multipart document uploader with MIME type and size verification.

## 4. Draft Persistence Rules
- Auto-save triggers 400ms after user input debounce completes.
- Draft payloads are serialized into `localStorage` under `formsaathi_draft_<templateId>`.
- Sensitive file blobs are excluded from browser storage snapshots.
- Stale drafts older than 14 days are purged on application bootstrap.
- Field Rule #1: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #2: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #3: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #4: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #5: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #6: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #7: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #8: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #9: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #10: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #11: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #12: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #13: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #14: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #15: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #16: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #17: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #18: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #19: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #20: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #21: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #22: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #23: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #24: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #25: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #26: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #27: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #28: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #29: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #30: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #31: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #32: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #33: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #34: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #35: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #36: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #37: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #38: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #39: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #40: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #41: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #42: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #43: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #44: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #45: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #46: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #47: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #48: Validate type safety, boundary constraints, and fallback defaults before step transition.
- Field Rule #49: Validate type safety, boundary constraints, and fallback defaults before step transition.
