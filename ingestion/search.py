"""Retrieval over form_chunks: keyword (Postgres full-text), vector (pgvector), and
hybrid (reciprocal rank fusion of the two). Vector search needs the embed step to have
run; keyword search works as soon as chunks are in the table.
"""

from __future__ import annotations

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
RRF_K = 60  # standard reciprocal-rank-fusion constant


def get_connection() -> psycopg.Connection:
    from pgvector.psycopg import register_vector

    load_dotenv(ROOT / ".env")
    conn = psycopg.connect(os.environ["DATABASE_URL"])
    register_vector(conn)
    return conn


_embed_model = None


def _get_embed_model():
    global _embed_model
    if _embed_model is None:
        from sentence_transformers import SentenceTransformer

        from ingest import EMBED_MODEL

        _embed_model = SentenceTransformer(EMBED_MODEL)
    return _embed_model


def keyword_search(conn, query: str, k: int = 5, portal: str | None = None) -> list[dict]:
    """Full-text search ranked by ts_rank_cd over the chunk text (the BM25-style baseline).

    Uses an OR of the query's lexemes rather than requiring every one to match: a natural-
    language question ANDed term-for-term against a short chunk very often matches zero rows
    even when the chunk clearly contains the answer plus one distinctive keyword (e.g. "PGD"),
    just not every word in the question. OR ranks partial matches instead of excluding them.
    """
    sql = """
        WITH query AS (
            SELECT replace(plainto_tsquery('english', %(q)s)::text, ' & ', ' | ')::tsquery AS tsq
        )
        SELECT chunk_id, source_id, portal, page, section, manual_section, text,
               ts_rank_cd(to_tsvector('english', text), query.tsq) AS score
        FROM form_chunks, query
        WHERE to_tsvector('english', text) @@ query.tsq
        {portal_filter}
        ORDER BY score DESC
        LIMIT %(k)s
    """.format(portal_filter="AND portal = %(portal)s" if portal else "")
    params = {"q": query, "k": k}
    if portal:
        params["portal"] = portal
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def vector_search(conn, query_embedding, k: int = 5, portal: str | None = None) -> list[dict]:
    """Cosine-similarity search over the stored embeddings."""
    sql = """
        SELECT chunk_id, source_id, portal, page, section, manual_section, text,
               1 - (embedding <=> %(emb)s) AS score
        FROM form_chunks
        WHERE embedding IS NOT NULL
        {portal_filter}
        ORDER BY embedding <=> %(emb)s
        LIMIT %(k)s
    """.format(portal_filter="AND portal = %(portal)s" if portal else "")
    params = {"emb": query_embedding, "k": k}
    if portal:
        params["portal"] = portal
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def embed_query(text: str):
    """Embed a query string with the same model/prefix convention used at ingest time."""
    model = _get_embed_model()
    return model.encode([f"query: {text}"], normalize_embeddings=True)[0]


def reciprocal_rank_fusion(*ranked_lists: list[dict], k: int = RRF_K) -> list[dict]:
    """Merge several ranked chunk lists by reciprocal rank fusion, keyed on chunk_id."""
    scores: dict[str, float] = {}
    rows: dict[str, dict] = {}
    for ranked in ranked_lists:
        for rank, row in enumerate(ranked, start=1):
            scores[row["chunk_id"]] = scores.get(row["chunk_id"], 0.0) + 1.0 / (k + rank)
            rows[row["chunk_id"]] = row
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    return [{**rows[chunk_id], "rrf_score": score} for chunk_id, score in ordered]


def hybrid_search(conn, query: str, k: int = 5, portal: str | None = None) -> list[dict]:
    # keyword_search now ranks by partial (OR) term overlap, so it returns far more weakly
    # relevant rows than the old AND-only version; keep its contribution to RRF narrower
    # (k, not max(k, 10)) so a handful of marginal keyword hits can't outvote a strong vector match.
    kw = keyword_search(conn, query, k=k, portal=portal)
    try:
        query_embedding = embed_query(query)
        vec = vector_search(conn, query_embedding, k=max(k, 10), portal=portal)
    except Exception as exc:  # embedding model not available yet, or no vectors stored
        print(f"[warn] vector search unavailable ({exc}); falling back to keyword-only")
        vec = []
    merged = reciprocal_rank_fusion(kw, vec) if vec else kw
    return merged[:k]


if __name__ == "__main__":
    import sys

    query = " ".join(sys.argv[1:]) or "what is the maximum size for the profile picture"
    with get_connection() as conn:
        print(f"--- keyword search: {query!r} ---")
        for row in keyword_search(conn, query, k=5):
            print(f"{row['chunk_id']:40s} score={row['score']:.3f}  {row['text'][:80]}")
        print(f"\n--- hybrid search: {query!r} ---")
        for row in hybrid_search(conn, query, k=5):
            print(f"{row['chunk_id']:40s} rrf={row.get('rrf_score', 0):.4f}  {row['text'][:80]}")
