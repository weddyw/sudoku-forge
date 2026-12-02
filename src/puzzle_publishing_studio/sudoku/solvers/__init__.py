"""Sudoku solvers: backtracking (uniqueness) and logical (easy difficulty)."""

from puzzle_publishing_studio.sudoku.solvers.backtracking import (
    count_solutions,
    has_unique_solution,
    solve,
)
from puzzle_publishing_studio.sudoku.solvers.logical import (
    LogicalSolveResult,
    LogicalStats,
    is_logically_solvable,
    logical_solve,
    logical_solve_with_stats,
)

__all__ = [
    "LogicalSolveResult",
    "LogicalStats",
    "count_solutions",
    "has_unique_solution",
    "is_logically_solvable",
    "logical_solve",
    "logical_solve_with_stats",
    "solve",
]
