"""Tests for batch generation, deduplication, and attempt limits."""

from __future__ import annotations

from pathlib import Path

import pytest

from puzzle_publishing_studio.core.exceptions import GenerationLimitExceeded
from puzzle_publishing_studio.sudoku.batch import BatchConfig, generate_batch
from puzzle_publishing_studio.sudoku.grid import grid_fingerprint


def _cfg(tmp_path: Path, **kwargs) -> BatchConfig:
    defaults = {
        "fingerprint_db": tmp_path / "fps.sqlite3",
        "persist_fingerprints": True,
        "check_persistent_store": True,
    }
    defaults.update(kwargs)
    return BatchConfig(**defaults)


def test_batch_config_rejects_bad_quantity() -> None:
    with pytest.raises(ValueError):
        BatchConfig(quantity=0)


def test_batch_config_rejects_bad_clue_range() -> None:
    with pytest.raises(ValueError):
        BatchConfig(min_clues=40, target_clues=36, max_clues=45)


def test_batch_reproducible_with_seed(tmp_path: Path) -> None:
    config = _cfg(
        tmp_path,
        quantity=3,
        seed=12345,
        target_clues=40,
        max_puzzle_attempts=50,
        persist_fingerprints=False,
        check_persistent_store=False,
    )
    a = generate_batch(config)
    b = generate_batch(config)
    assert a.seed_used == 12345
    assert len(a.puzzles) == 3
    assert [p.puzzle for p in a.puzzles] == [p.puzzle for p in b.puzzles]


def test_batch_puzzles_are_unique(tmp_path: Path) -> None:
    batch = generate_batch(
        _cfg(tmp_path, quantity=5, seed=2024, target_clues=40, max_puzzle_attempts=80)
    )
    fingerprints = [grid_fingerprint(p.puzzle) for p in batch.puzzles]
    assert len(fingerprints) == len(set(fingerprints))
    assert batch.stats.accepted == 5


def test_batch_all_easy_and_valid(tmp_path: Path) -> None:
    batch = generate_batch(
        _cfg(tmp_path, quantity=5, seed=7, target_clues=38, max_puzzle_attempts=80)
    )
    for puzzle in batch.puzzles:
        assert puzzle.is_valid
        assert puzzle.logical_solvable
        assert puzzle.unique_solution
        assert puzzle.logical_stats.total_steps >= 0
        assert 30 <= puzzle.clue_count <= 45


def test_batch_limit_exceeded(tmp_path: Path) -> None:
    with pytest.raises(GenerationLimitExceeded):
        generate_batch(
            _cfg(
                tmp_path,
                quantity=5,
                seed=1,
                max_puzzle_attempts=1,
            )
        )


def test_persistent_store_rejects_cross_run_duplicates(tmp_path: Path) -> None:
    db = tmp_path / "shared.sqlite3"
    first = generate_batch(
        BatchConfig(
            quantity=2,
            seed=99,
            target_clues=40,
            max_puzzle_attempts=40,
            fingerprint_db=db,
            book_id="book-a",
        )
    )
    assert first.count == 2
    # Same seed reproduces the same first puzzles; with attempts capped at 2,
    # both candidates are persistent duplicates and the batch must fail.
    with pytest.raises(GenerationLimitExceeded):
        generate_batch(
            BatchConfig(
                quantity=2,
                seed=99,
                target_clues=40,
                max_puzzle_attempts=2,
                fingerprint_db=db,
                book_id="book-b",
            )
        )
