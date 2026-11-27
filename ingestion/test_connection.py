"""Quick check that DATABASE_URL works and pgvector is enabled. Run: python test_connection.py"""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")


def main() -> None:
    database_url = os.environ["DATABASE_URL"]
    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT version()")
            print("[ok] connected:", cur.fetchone()[0].split(",")[0])

            cur.execute("SELECT extname FROM pg_extension WHERE extname = 'vector'")
            row = cur.fetchone()
            if row:
                print("[ok] pgvector extension is enabled")
            else:
                print("[warn] pgvector extension not found; it will be created on first embed run")


if __name__ == "__main__":
    main()
