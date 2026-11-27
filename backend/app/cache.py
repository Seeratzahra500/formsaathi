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
    conn.commit()


def get_cached(conn: psycopg.Connection, portal: str, field_label: str, lang: str) -> dict[str, Any] | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT explanation, example, status, citations
            FROM explain_cache
            WHERE portal = %s AND field_label = %s AND lang = %s
            """,
            (portal, field_label, lang),
        )
        row = cur.fetchone()
    if row is None:
        return None
    return {
        "explanation": row["explanation"],
        "example": row["example"],
        "status": row["status"],
        "citations": row["citations"],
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
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO explain_cache (portal, field_label, lang, explanation, example, status, citations)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (portal, field_label, lang) DO UPDATE SET
                explanation = EXCLUDED.explanation,
                example = EXCLUDED.example,
                status = EXCLUDED.status,
                citations = EXCLUDED.citations,
                created_at = now()
            """,
            (portal, field_label, lang, explanation, example, status, json.dumps(citations)),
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
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO explain_logs
                (portal, field_label, lang, cached, status, latency_ms,
                 prompt_tokens, completion_tokens, total_tokens, approx_cost_usd)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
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
            ),
        )
    conn.commit()
