"""Sudoku solvers: backtracking (uniqueness) and logical (easy difficulty)."""

from puzzle_publishing_studio.sudoku.solvers.backtracking import (
    count_solutions,
    has_unique_solution,
    solve,
)
from puzzle_publishing_studio.sudoku.solvers.logical import (
    logical_solve,
    is_logically_solvable,
)

__all__ = [
    "count_solutions",
    "has_unique_solution",
    "is_logically_solvable",
    "logical_solve",
    "solve",
]
