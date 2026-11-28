"""Tests for solution and puzzle generation."""

from __future__ import annotations

import random

import pytest

from puzzle_publishing_studio.core.exceptions import PuzzleValidationError
from puzzle_publishing_studio.sudoku.generator import generate_puzzle, generate_solution
from puzzle_publishing_studio.sudoku.grid import (
    copy_grid,
    empty_grid,
    is_complete_solution,
)
from puzzle_publishing_studio.sudoku.solvers.backtracking import has_unique_solution
from puzzle_publishing_studio.sudoku.solvers.logical import is_logically_solvable


def test_generate_solution_valid_and_seeded() -> None:
    a = generate_solution(random.Random(7))
    b = generate_solution(random.Random(7))
    c = generate_solution(random.Random(8))
    assert is_complete_solution(a)
    assert a == b
    assert a != c


def test_generate_puzzle_is_easy_and_unique(rng) -> None:
    result = generate_puzzle(rng, target_clues=40, min_clues=30)
    assert result.is_valid
    assert result.unique_solution
    assert result.logical_solvable
    assert result.solution_matches
    assert result.clue_count >= 30
    assert has_unique_solution(result.puzzle)
    assert is_logically_solvable(result.puzzle)
    assert is_complete_solution(result.solution)


def test_generate_puzzle_reproducible() -> None:
    a = generate_puzzle(random.Random(99), target_clues=40)
    b = generate_puzzle(random.Random(99), target_clues=40)
    assert a.puzzle == b.puzzle
    assert a.solution == b.solution


def test_invalid_solution_rejected() -> None:
    with pytest.raises(PuzzleValidationError):
        generate_puzzle(random.Random(1), solution=empty_grid())


def test_invalid_target_clues() -> None:
    with pytest.raises(ValueError):
        generate_puzzle(random.Random(1), target_clues=10, min_clues=30)


def test_puzzle_preserves_clues_from_solution(rng) -> None:
    solution = generate_solution(rng)
    result = generate_puzzle(rng, solution=copy_grid(solution), target_clues=45)
    for r in range(9):
        for c in range(9):
            if result.puzzle[r][c] != 0:
                assert result.puzzle[r][c] == solution[r][c]
