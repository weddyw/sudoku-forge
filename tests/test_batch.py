"""Tests for batch generation, deduplication, and attempt limits."""

from __future__ import annotations

import pytest

from puzzle_publishing_studio.core.exceptions import GenerationLimitExceeded
from puzzle_publishing_studio.sudoku.batch import BatchConfig, generate_batch
from puzzle_publishing_studio.sudoku.grid import grid_fingerprint


def test_batch_config_rejects_bad_quantity() -> None:
    with pytest.raises(ValueError):
        BatchConfig(quantity=0)


def test_batch_reproducible_with_seed() -> None:
    config = BatchConfig(quantity=3, seed=12345, target_clues=40, max_puzzle_attempts=50)
    a = generate_batch(config)
    b = generate_batch(config)
    assert a.seed_used == 12345
    assert len(a.puzzles) == 3
    assert [p.puzzle for p in a.puzzles] == [p.puzzle for p in b.puzzles]


def test_batch_puzzles_are_unique() -> None:
    batch = generate_batch(
        BatchConfig(quantity=5, seed=2024, target_clues=40, max_puzzle_attempts=80)
    )
    fingerprints = [grid_fingerprint(p.puzzle) for p in batch.puzzles]
    assert len(fingerprints) == len(set(fingerprints))


def test_batch_all_easy_and_valid() -> None:
    batch = generate_batch(
        BatchConfig(quantity=5, seed=7, target_clues=38, max_puzzle_attempts=80)
    )
    for puzzle in batch.puzzles:
        assert puzzle.is_valid
        assert puzzle.logical_solvable
        assert puzzle.unique_solution


def test_batch_limit_exceeded() -> None:
    with pytest.raises(GenerationLimitExceeded):
        generate_batch(
            BatchConfig(
                quantity=5,
                seed=1,
                max_puzzle_attempts=1,  # intentionally too low
            )
        )
