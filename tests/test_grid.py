"""Tests for Sudoku grid helpers."""

from __future__ import annotations

from puzzle_publishing_studio.sudoku.grid import (
    SIZE,
    clue_count,
    empty_grid,
    grid_fingerprint,
    is_complete_solution,
    is_safe,
    is_valid_shape,
)


def test_empty_grid_shape() -> None:
    grid = empty_grid()
    assert is_valid_shape(grid)
    assert clue_count(grid) == 0


def test_is_safe_rejects_row_conflict() -> None:
    grid = empty_grid()
    grid[0][0] = 5
    assert not is_safe(grid, 0, 3, 5)
    assert is_safe(grid, 1, 3, 5)


def test_complete_solution_fixture(solution) -> None:
    assert is_complete_solution(solution)
    assert clue_count(solution) == SIZE * SIZE


def test_fingerprint_stable(solution) -> None:
    assert grid_fingerprint(solution) == grid_fingerprint(solution)
    assert len(grid_fingerprint(solution)) == 81
