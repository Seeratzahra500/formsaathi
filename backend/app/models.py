from typing import Literal

from pydantic import BaseModel


class FieldIn(BaseModel):
    label: str
    section: str | None = None


class ExplainRequest(BaseModel):
    portal: str
    lang: Literal["en", "ur"] = "en"
    fields: list[FieldIn]


class AiFallback(BaseModel):
    explanation: str
    example: str | None = None


class Passage(BaseModel):
    chunk_id: str
    page: int | None = None
    text: str


class ExplainResult(BaseModel):
    label: str
    explanation: str | None
    example: str | None
    status: Literal["Supported", "Partly", "Not documented", "Unavailable"]
    citations: list[str]
    cached: bool
    latency_ms: float
    ai_fallback: AiFallback | None = None
    # Only for status "Unavailable" (the AI call failed, e.g. rate limit): the raw HEC text that
    # retrieval found, shown instead of a written explanation, and when to try again.
    passages: list[Passage] | None = None
    retry_after_s: int | None = None


class ExplainResponse(BaseModel):
    results: list[ExplainResult]


class Rule(BaseModel):
    field: str
    type: str
    value: str | int | float | list | dict
    source: str | None = None


class RulesResponse(BaseModel):
    portal: str
    rules: list[Rule]


class ChecklistItem(BaseModel):
    id: str
    label: str
    required: bool = True


class ChecklistResponse(BaseModel):
    portal: str
    items: list[ChecklistItem]


class EmailChecklistRequest(BaseModel):
    portal: str
    email: str


class EmailChecklistResponse(BaseModel):
    sent: bool
    error: str | None = None


class MatchFieldRequest(BaseModel):
    label: str


class MatchFieldResponse(BaseModel):
    field_id: str | None
    confidence: float
    method: Literal["exact", "embedding", "unknown"]
