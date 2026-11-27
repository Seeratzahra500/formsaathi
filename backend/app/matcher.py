"""Label-to-field matcher: maps an on-page form label (e.g. "Profile Picture",
a reworded "Upload your photo", or an Urdu label) to one of the 42 known field_ids
in evaluation/field_records.json, or None below a confidence threshold.

Two-tier, no training (per the team's simplified plan, replacing the earlier
trained-classifier design):
  1. Exact match: normalize both sides (lowercase, strip punctuation/*, collapse
     whitespace to _) and compare directly against the canonical label. Instant,
     no model call, and correct whenever the page uses HEC's own wording.
  2. Embedding similarity fallback: only when no exact match, using the same
     multilingual-e5-small model ingestion/search.py already uses for RAG, so no
     second model has to be loaded. Nearest canonical label by cosine similarity;
     below MATCH_THRESHOLD returns None ("unknown") rather than a low-confidence guess.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from .ingestion_path import REPO_ROOT

FIELD_RECORDS_FILE = REPO_ROOT / "evaluation" / "field_records.json"
MATCH_THRESHOLD = 0.85  # cosine similarity on the embedding fallback; calibrated by sweep against matcher_test_set.json (see evaluate_matcher.py)


class MatchResult(NamedTuple):
    field_id: str | None
    confidence: float
    method: str  # "exact" | "embedding" | "unknown"


def _normalize(label: str) -> str:
    cleaned = re.sub(r"[*:]", "", label).strip().lower()
    cleaned = re.sub(r"[^\w\s]", "", cleaned)
    return re.sub(r"\s+", "_", cleaned)


@lru_cache(maxsize=1)
def _load_fields() -> list[dict]:
    data = json.loads(FIELD_RECORDS_FILE.read_text(encoding="utf-8"))
    return data["fields"]


@lru_cache(maxsize=1)
def _exact_index() -> dict[str, str]:
    """normalized canonical label -> field_id, plus the field_id's own normalized form
    (so a page that already uses the id-shaped text, or HEC's exact wording, both hit)."""
    index: dict[str, str] = {}
    for f in _load_fields():
        index[_normalize(f["label"])] = f["field_id"]
        index[f["field_id"]] = f["field_id"]
    return index


_embed_model = None
_field_embeddings = None  # list[(field_id, label, vector)], built lazily


def _get_embed_model():
    global _embed_model
    if _embed_model is None:
        from sentence_transformers import SentenceTransformer

        from ingest import EMBED_MODEL

        _embed_model = SentenceTransformer(EMBED_MODEL)
    return _embed_model


def _get_field_embeddings():
    global _field_embeddings
    if _field_embeddings is None:
        model = _get_embed_model()
        fields = _load_fields()
        # Both sides are short form-field labels, not a query/document pair, so a symmetric
        # "query:" prefix on both measured slightly better here than the usual asymmetric
        # query/passage convention (38/50 vs 36/50 top-1 matches on the test set).
        texts = [f"query: {f['label']}" for f in fields]
        vectors = model.encode(texts, normalize_embeddings=True)
        _field_embeddings = list(zip([f["field_id"] for f in fields], [f["label"] for f in fields], vectors))
    return _field_embeddings


def best_embedding_candidate(label: str) -> tuple[str | None, float]:
    """Best (field_id, cosine_score) by embedding similarity alone, with no threshold
    applied -- the raw candidate, so callers (match_label, the threshold-sweep
    evaluation script) can each decide what to do with the score."""
    import numpy as np

    model = _get_embed_model()
    query_vec = model.encode([f"query: {label}"], normalize_embeddings=True)[0]
    best_field_id, best_score = None, -1.0
    for field_id, _canonical_label, vec in _get_field_embeddings():
        score = float(np.dot(query_vec, vec))
        if score > best_score:
            best_field_id, best_score = field_id, score
    return best_field_id, best_score


def match_label(label: str) -> MatchResult:
    normalized = _normalize(label)
    exact = _exact_index().get(normalized)
    if exact:
        return MatchResult(field_id=exact, confidence=1.0, method="exact")

    best_field_id, best_score = best_embedding_candidate(label)
    if best_score >= MATCH_THRESHOLD:
        return MatchResult(field_id=best_field_id, confidence=best_score, method="embedding")
    return MatchResult(field_id=None, confidence=best_score, method="unknown")
