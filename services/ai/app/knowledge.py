import os
import re
import sqlite3
from pathlib import Path
from typing import Any

DB_PATH = Path(os.getenv("KNOWLEDGE_DB_PATH", "/data/knowledge.sqlite3"))
ALLOWED_LICENSES = {"public_domain", "cc0", "cc_by", "licensed"}


def connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize() -> None:
    with connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sources (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                license TEXT NOT NULL,
                attribution TEXT NOT NULL,
                source_url TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS passages
            USING fts5(content, source_id UNINDEXED)
        """)


def search(query: str, limit: int = 5) -> list[dict[str, Any]]:
    terms = re.findall(r"[\w]{3,}", query.lower())[:12]
    if not terms:
        return []
    match_query = " OR ".join(f'"{term}"' for term in terms)
    initialize()
    with connection() as conn:
        rows = conn.execute("""
            SELECT p.content, s.title, s.author, s.license, s.attribution, s.source_url
            FROM passages p
            JOIN sources s ON s.id = CAST(p.source_id AS INTEGER)
            WHERE passages MATCH ?
              AND s.license IN ('public_domain', 'cc0', 'cc_by', 'licensed')
            ORDER BY bm25(passages)
            LIMIT ?
        """, (match_query, limit)).fetchall()
    return [dict(row) for row in rows]
