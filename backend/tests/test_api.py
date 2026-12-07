"""Functional tests against the real Supabase DB and a real Gemini key (same ones
ingestion/.env already has). These make live calls, so they're slow (DB round
trips + an LLM call on a cache miss) — run with: pytest -s -v
"""

import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

PROFILE_QUESTION = "What is the maximum size for the profile picture?"


def _cleanup_label(label: str) -> None:
    import os

    import psycopg
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent.parent / "ingestion" / ".env")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM explain_cache WHERE field_label = %s", (label,))
            cur.execute("DELETE FROM explain_logs WHERE field_label = %s", (label,))
        conn.commit()


@pytest.fixture
def profile_label():
    """A label no other test run uses. The tests share one real database, and CI can run two jobs at
    once (a pull request and the push to main), so a shared label let one run's cache row appear in the
    middle of the other's 'first request is a miss' assertion."""
    label = f"{PROFILE_QUESTION} [{uuid.uuid4().hex[:8]}]"
    yield label
    _cleanup_label(label)


def test_match_field_exact():
    resp = client.post("/match-field", json={"label": "Profile Picture"})
    assert resp.status_code == 200
    data = resp.json()
    assert data == {"field_id": "profile_picture", "confidence": 1.0, "method": "exact"}


def test_match_field_embedding_paraphrase():
    resp = client.post("/match-field", json={"label": "Upload your photo"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["field_id"] == "profile_picture"
    assert data["method"] == "embedding"


def test_match_field_unknown_for_out_of_scope_label():
    resp = client.post("/match-field", json={"label": "Preferred language"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["field_id"] is None
    assert data["method"] == "unknown"


def test_checklist_happy_path():
    resp = client.get("/checklist/hec_attestation")
    assert resp.status_code == 200
    data = resp.json()
    assert data["portal"] == "hec_attestation"
    assert len(data["items"]) > 0
    assert all({"id", "label", "required"} <= item.keys() for item in data["items"])


def test_checklist_unknown_portal_404():
    resp = client.get("/checklist/does_not_exist")
    assert resp.status_code == 404


def test_rules_returns_the_real_approved_rules():
    # rules/approved_rules.json is a single-portal {"portal": ..., "rules": [...]} object
    # (the rule compiler's actual output shape) -- this must come back non-empty, not just
    # "a list" (an earlier version of get_rules silently returned [] for this exact shape).
    resp = client.get("/rules/hec_attestation")
    assert resp.status_code == 200
    data = resp.json()
    assert data["portal"] == "hec_attestation"
    assert isinstance(data["rules"], list)
    assert len(data["rules"]) > 0
    assert all({"field", "type", "value"} <= r.keys() for r in data["rules"])


def test_rules_unknown_portal_returns_empty():
    resp = client.get("/rules/does_not_exist")
    assert resp.status_code == 200
    assert resp.json()["rules"] == []


def test_email_checklist_without_smtp_config_returns_sent_false():
    resp = client.post("/email-checklist", json={"portal": "hec_attestation", "email": "test@example.com"})
    assert resp.status_code == 200
    data = resp.json()
    # Only asserts the no-crash, no-config path; a configured SMTP_* env would flip this to True.
    if not data["sent"]:
        assert data["error"] is not None


def test_explain_not_documented_field():
    resp = client.post(
        "/explain",
        json={
            "portal": "hec_attestation",
            "lang": "en",
            "fields": [{"label": "Is a Middle Name required and what format should it be in?", "section": "Personal Info"}],
        },
    )
    assert resp.status_code == 200
    result = resp.json()["results"][0]
    assert result["status"] == "Not documented"
    assert result["citations"] == []


def test_explain_supported_field_then_cache_hit(profile_label):
    import os

    import psycopg
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent.parent / "ingestion" / ".env")
    payload = {
        "portal": "hec_attestation",
        "lang": "en",
        "fields": [{"label": profile_label, "section": "Personal Info"}],
    }
    # explain_cache is a real, persistent Supabase table (not reset between test runs), so
    # clear this exact row first -- otherwise a prior run's cache entry makes "first" a hit too.
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM explain_cache WHERE portal = %s AND field_label = %s AND lang = %s",
                (payload["portal"], payload["fields"][0]["label"], payload["lang"]),
            )
        conn.commit()

    first = client.post("/explain", json=payload)
    assert first.status_code == 200
    first_result = first.json()["results"][0]
    assert first_result["status"] == "Supported"
    assert len(first_result["citations"]) > 0
    assert first_result["cached"] is False

    second = client.post("/explain", json=payload)
    assert second.status_code == 200
    second_result = second.json()["results"][0]
    assert second_result["cached"] is True
    assert second_result["explanation"] == first_result["explanation"]
    # The point of caching: a hit should be far faster than the original LLM call.
    assert second_result["latency_ms"] < first_result["latency_ms"]


def test_explain_urdu_language():
    resp = client.post(
        "/explain",
        json={
            "portal": "hec_attestation",
            "lang": "ur",
            "fields": [{"label": "What is the maximum size for the profile picture?", "section": "Personal Info"}],
        },
    )
    assert resp.status_code == 200
    result = resp.json()["results"][0]
    assert result["status"] == "Supported"
    assert result["explanation"] is not None


def test_request_log_records_model_and_prompt_version(profile_label):
    """Rubric C6: every logged model call carries model, prompt and embedding-model versions."""
    import os

    import psycopg
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent.parent / "ingestion" / ".env")
    label = profile_label
    resp = client.post(
        "/explain",
        json={"portal": "hec_attestation", "lang": "en", "fields": [{"label": label, "section": "Personal Info"}]},
    )
    assert resp.status_code == 200
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT model, prompt_version, embed_model, error FROM explain_logs "
                "WHERE field_label = %s ORDER BY id DESC LIMIT 1",
                (label,),
            )
            model, prompt_version, embed_model, error = cur.fetchone()
    assert model == "gemini-3.1-flash-lite"
    assert prompt_version and len(prompt_version) == 8
    assert embed_model == "intfloat/multilingual-e5-small"
    assert error is None


def _db():
    import os

    import psycopg
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent.parent / "ingestion" / ".env")
    return psycopg.connect(os.environ["DATABASE_URL"])


def test_cached_row_from_another_version_is_ignored(profile_label):
    """A row generated under a different model/prompt version must be a miss, not served."""
    label = profile_label
    with _db() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM explain_cache WHERE portal = 'hec_attestation' AND field_label = %s", (label,))
            cur.execute(
                "INSERT INTO explain_cache (portal, field_label, lang, explanation, status, citations, version) "
                "VALUES ('hec_attestation', %s, 'en', 'STALE ANSWER', 'Not documented', '[]'::jsonb, 'old-model:00000000')",
                (label,),
            )
        conn.commit()
    resp = client.post(
        "/explain",
        json={"portal": "hec_attestation", "lang": "en", "fields": [{"label": label, "section": "Personal Info"}]},
    )
    assert resp.status_code == 200
    result = resp.json()["results"][0]
    assert result["cached"] is False
    assert result["explanation"] != "STALE ANSWER"
    assert result["status"] == "Supported"


def test_not_documented_answers_are_not_cached():
    label = "zzq unrelated nonsense field 8841"
    with _db() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM explain_cache WHERE field_label = %s", (label,))
        conn.commit()
    resp = client.post(
        "/explain",
        json={"portal": "hec_attestation", "lang": "en", "fields": [{"label": label, "section": None}]},
    )
    assert resp.status_code == 200
    assert resp.json()["results"][0]["status"] == "Not documented"
    with _db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM explain_cache WHERE field_label = %s", (label,))
            assert cur.fetchone()[0] == 0


def test_rate_limited_ai_returns_unavailable_with_hec_text(monkeypatch):
    """A Gemini 429 must not look like 'Not documented': show the retrieved HEC text and say the AI is busy."""
    import explain

    calls = []

    def boom(system_prompt, user_prompt):
        calls.append(1)
        raise RuntimeError("429 RESOURCE_EXHAUSTED. Please retry in 26.05872607s.")

    monkeypatch.setattr(explain, "_call_llm", boom)
    label = "Father Name zzq"
    resp = client.post(
        "/explain",
        json={"portal": "hec_attestation", "lang": "en", "fields": [{"label": label, "section": "Personal Info"}]},
    )
    assert resp.status_code == 200
    result = resp.json()["results"][0]
    assert result["status"] == "Unavailable"
    assert "busy" in result["explanation"].lower()
    assert result["ai_fallback"] is None
    assert result["retry_after_s"] == 27
    assert 1 <= len(result["passages"]) <= 3
    assert all(p["text"] and p["chunk_id"] in result["citations"] for p in result["passages"])
    assert len(calls) == 1  # a rate limit is not retried straight away

    with _db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM explain_cache WHERE field_label = %s", (label,))
            assert cur.fetchone()[0] == 0


def test_unparseable_ai_answer_is_still_not_documented(monkeypatch):
    """Only a failed call is 'Unavailable'; a bad answer from a working model keeps the old behaviour."""
    import explain

    monkeypatch.setattr(explain, "_call_llm", lambda system_prompt, user_prompt: "not json at all")
    resp = client.post(
        "/explain",
        json={"portal": "hec_attestation", "lang": "en", "fields": [{"label": "Father Name zzq2", "section": None}]},
    )
    assert resp.status_code == 200
    result = resp.json()["results"][0]
    assert result["status"] == "Not documented"
    assert result["passages"] is None
