"""Explanation cache + request logging in the same Supabase database the
ingestion pipeline already uses (DATABASE_URL in ingestion/.env). A cache hit on
(portal, field_label, lang) skips the model call entirely, which is the
distinction rubric D5 wants (cached vs. uncached latency measured separately).
"""

from __future__ import annotations

import json
from typing import Any

import psycopg
from psycopg.rows import dict_row


def ensure_schema(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS explain_cache (
                portal TEXT NOT NULL,
                field_label TEXT NOT NULL,
                lang TEXT NOT NULL,
                explanation TEXT,
                example TEXT,
                status TEXT NOT NULL,
                citations JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                PRIMARY KEY (portal, field_label, lang)
            )
            """
        )
        # Added after the table already existed in production, so a plain CREATE TABLE
        # IF NOT EXISTS above would never add it to existing rows/deployments.
        cur.execute("ALTER TABLE explain_cache ADD COLUMN IF NOT EXISTS ai_fallback JSONB")
        # model + prompt version the row was generated with; rows from any other version are
        # treated as misses, so a prompt/model change refreshes stale answers automatically.
        cur.execute("ALTER TABLE explain_cache ADD COLUMN IF NOT EXISTS version TEXT")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS explain_logs (
                id BIGSERIAL PRIMARY KEY,
                portal TEXT NOT NULL,
                field_label TEXT NOT NULL,
                lang TEXT NOT NULL,
                cached BOOLEAN NOT NULL,
                status TEXT NOT NULL,
                latency_ms DOUBLE PRECISION NOT NULL,
                prompt_tokens INTEGER,
                completion_tokens INTEGER,
                total_tokens INTEGER,
                approx_cost_usd DOUBLE PRECISION,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        # Observability columns added after the table existed (rubric C6).
        for col in ("model TEXT", "prompt_version TEXT", "embed_model TEXT", "error TEXT", "n_llm_calls INTEGER"):
            cur.execute(f"ALTER TABLE explain_logs ADD COLUMN IF NOT EXISTS {col}")
    conn.commit()


def get_cached(
    conn: psycopg.Connection, portal: str, field_label: str, lang: str, version: str
) -> dict[str, Any] | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT explanation, example, status, citations, ai_fallback
            FROM explain_cache
            WHERE portal = %s AND field_label = %s AND lang = %s AND version = %s
            """,
            (portal, field_label, lang, version),
        )
        row = cur.fetchone()
    if row is None:
        return None
    return {
        "explanation": row["explanation"],
        "example": row["example"],
        "status": row["status"],
        "citations": row["citations"],
        "ai_fallback": row["ai_fallback"],
    }


def put_cached(
    conn: psycopg.Connection,
    portal: str,
    field_label: str,
    lang: str,
    explanation: str | None,
    example: str | None,
    status: str,
    citations: list[str],
    ai_fallback: dict | None = None,
    version: str | None = None,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO explain_cache (portal, field_label, lang, explanation, example, status, citations, ai_fallback, version)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (portal, field_label, lang) DO UPDATE SET
                explanation = EXCLUDED.explanation,
                example = EXCLUDED.example,
                status = EXCLUDED.status,
                citations = EXCLUDED.citations,
                ai_fallback = EXCLUDED.ai_fallback,
                version = EXCLUDED.version,
                created_at = now()
            """,
            (portal, field_label, lang, explanation, example, status, json.dumps(citations),
             json.dumps(ai_fallback) if ai_fallback is not None else None, version),
        )
    conn.commit()


def log_request(
    conn: psycopg.Connection,
    *,
    portal: str,
    field_label: str,
    lang: str,
    cached: bool,
    status: str,
    latency_ms: float,
    prompt_tokens: int | None,
    completion_tokens: int | None,
    total_tokens: int | None,
    approx_cost_usd: float | None,
    model: str | None = None,
    prompt_version: str | None = None,
    embed_model: str | None = None,
    error: str | None = None,
    n_llm_calls: int | None = None,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO explain_logs
                (portal, field_label, lang, cached, status, latency_ms,
                 prompt_tokens, completion_tokens, total_tokens, approx_cost_usd,
                 model, prompt_version, embed_model, error, n_llm_calls)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                portal,
                field_label,
                lang,
                cached,
                status,
                latency_ms,
                prompt_tokens,
                completion_tokens,
                total_tokens,
                approx_cost_usd,
                model,
                prompt_version,
                embed_model,
                error,
                n_llm_calls,
            ),
        )
    conn.commit()
