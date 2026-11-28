"""Tests for exact/canonical fingerprints and SQLite store."""

from __future__ import annotations

from pathlib import Path

from puzzle_publishing_studio.sudoku.fingerprints import (
    canonical_fingerprint,
    exact_fingerprint,
)
from puzzle_publishing_studio.sudoku.generator import generate_puzzle
from puzzle_publishing_studio.sudoku.grid import copy_grid
from puzzle_publishing_studio.sudoku.store import FingerprintStore
import random


def test_digit_renaming_shares_canonical_fingerprint() -> None:
    result = generate_puzzle(random.Random(5), target_clues=40, min_clues=30, max_clues=45)
    original = result.puzzle
    # Remap digits 1..9 -> 2,3,4,5,6,7,8,9,1
    remap = {d: (d % 9) + 1 for d in range(1, 10)}
    renamed = [[remap.get(cell, 0) for cell in row] for row in original]

    assert exact_fingerprint(original) != exact_fingerprint(renamed)
    assert canonical_fingerprint(original) == canonical_fingerprint(renamed)


def test_fingerprint_store_roundtrip(tmp_path: Path) -> None:
    db = tmp_path / "fp.sqlite3"
    with FingerprintStore(db) as store:
        store.add(exact="abc", canonical="can1", clue_count=36, book_id="t")
        assert store.contains_exact("abc")
        assert store.contains_canonical("can1")
        assert store.is_duplicate("abc", "other")
        assert store.is_duplicate("zzz", "can1")
        assert not store.is_duplicate("zzz", "can2")
        assert store.count() == 1
