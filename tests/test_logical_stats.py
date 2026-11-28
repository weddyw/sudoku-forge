"""Tests for logical solver statistics."""

from __future__ import annotations

import random

from puzzle_publishing_studio.sudoku.generator import generate_puzzle
from puzzle_publishing_studio.sudoku.solvers.logical import logical_solve_with_stats


def test_logical_stats_recorded_on_generated_puzzle() -> None:
    result = generate_puzzle(random.Random(12), target_clues=40, min_clues=30, max_clues=45)
    assert result.logical_solvable
    assert result.logical_stats.solved
    assert result.logical_stats.total_steps == (
        result.logical_stats.naked_singles + result.logical_stats.hidden_singles
    )
    assert result.logical_stats.total_steps >= 81 - result.clue_count


def test_logical_solve_with_stats_empty_unsolved() -> None:
    from puzzle_publishing_studio.sudoku.grid import empty_grid

    outcome = logical_solve_with_stats(empty_grid())
    assert not outcome.solved
    assert outcome.stats.total_steps == 0
