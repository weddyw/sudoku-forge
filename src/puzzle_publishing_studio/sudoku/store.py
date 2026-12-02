"""Persistent SQLite storage for puzzle fingerprints across book runs."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_DB_PATH = Path("output/puzzle_fingerprints.sqlite3")


@dataclass(frozen=True)
class StoredFingerprint:
    exact: str
    canonical: str
    clue_count: int
    book_id: str | None
    created_at: str


class FingerprintStore:
    """SQLite-backed store that rejects exact and digit-renaming duplicates."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else DEFAULT_DB_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS fingerprints (
                exact TEXT PRIMARY KEY,
                canonical TEXT NOT NULL,
                clue_count INTEGER NOT NULL,
                book_id TEXT,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_fingerprints_canonical
                ON fingerprints(canonical);
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> FingerprintStore:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def contains_exact(self, exact: str) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM fingerprints WHERE exact = ? LIMIT 1",
            (exact,),
        ).fetchone()
        return row is not None

    def contains_canonical(self, canonical: str) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM fingerprints WHERE canonical = ? LIMIT 1",
            (canonical,),
        ).fetchone()
        return row is not None

    def is_duplicate(self, exact: str, canonical: str) -> bool:
        return self.contains_exact(exact) or self.contains_canonical(canonical)

    def add(
        self,
        *,
        exact: str,
        canonical: str,
        clue_count: int,
        book_id: str | None = None,
    ) -> None:
        created_at = datetime.now(timezone.utc).isoformat()
        self._conn.execute(
            """
            INSERT INTO fingerprints (exact, canonical, clue_count, book_id, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (exact, canonical, clue_count, book_id, created_at),
        )
        self._conn.commit()

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) AS n FROM fingerprints").fetchone()
        return int(row["n"])

    def clear(self) -> None:
        self._conn.execute("DELETE FROM fingerprints")
        self._conn.commit()
