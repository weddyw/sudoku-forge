"""Tests for backtracking and logical solvers."""

from __future__ import annotations

from puzzle_publishing_studio.sudoku.grid import copy_grid, empty_grid, is_complete_solution
from puzzle_publishing_studio.sudoku.solvers.backtracking import (
    count_solutions,
    has_unique_solution,
    solve,
)
from puzzle_publishing_studio.sudoku.solvers.logical import (
    is_logically_solvable,
    logical_solve,
)


def test_backtracking_solves_full_solution(solution) -> None:
    assert solve(solution) == solution


def test_backtracking_solves_partial(solution) -> None:
    puzzle = copy_grid(solution)
    # Remove a handful of cells.
    for r, c in ((0, 0), (1, 4), (4, 4), (8, 8), (2, 7)):
        puzzle[r][c] = 0
    solved = solve(puzzle)
    assert solved is not None
    assert is_complete_solution(solved)
    assert solved == solution


def test_empty_grid_has_many_solutions() -> None:
    assert count_solutions(empty_grid(), limit=2) == 2
    assert not has_unique_solution(empty_grid())


def test_full_solution_is_unique(solution) -> None:
    assert has_unique_solution(solution)
    assert count_solutions(solution, limit=2) == 1


def test_logical_solver_handles_near_complete(solution) -> None:
    puzzle = copy_grid(solution)
    puzzle[0][0] = 0  # naked/hidden single should recover this
    result = logical_solve(puzzle)
    assert result is not None
    assert result == solution
    assert is_logically_solvable(puzzle)


def test_logical_solver_rejects_empty_grid() -> None:
    # Empty grid cannot be solved with singles alone.
    assert logical_solve(empty_grid()) is None
    assert not is_logically_solvable(empty_grid())


def test_contradictory_puzzle() -> None:
    grid = empty_grid()
    grid[0][0] = 1
    grid[0][1] = 1  # row conflict
    assert solve(grid) is None
    assert count_solutions(grid, limit=2) == 0
    assert logical_solve(grid) is None
