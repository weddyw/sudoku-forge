"""Backtracking solver used for uniqueness verification and solution filling."""

from __future__ import annotations

from puzzle_publishing_studio.sudoku.grid import (
    DIGITS,
    SIZE,
    Grid,
    candidates,
    clues_are_consistent,
    copy_grid,
    is_safe,
)


def solve(grid: Grid) -> Grid | None:
    """Return one completed solution, or None if unsolvable.

    Mutates a working copy; the input grid is left unchanged.
    """
    if not clues_are_consistent(grid):
        return None
    working = copy_grid(grid)
    if _solve_inplace(working):
        return working
    return None


def _select_empty(grid: Grid) -> tuple[int, int] | None:
    """Pick the empty cell with the fewest candidates (MRV heuristic)."""
    best: tuple[int, int] | None = None
    best_count = SIZE + 1
    for r in range(SIZE):
        for c in range(SIZE):
            if grid[r][c] != 0:
                continue
            count = len(candidates(grid, r, c))
            if count == 0:
                return r, c
            if count < best_count:
                best = (r, c)
                best_count = count
                if best_count == 1:
                    return best
    return best


def _solve_inplace(grid: Grid) -> bool:
    empty = _select_empty(grid)
    if empty is None:
        return True
    row, col = empty
    for digit in DIGITS:
        if is_safe(grid, row, col, digit):
            grid[row][col] = digit
            if _solve_inplace(grid):
                return True
            grid[row][col] = 0
    return False


def count_solutions(grid: Grid, limit: int = 2) -> int:
    """Count solutions up to *limit* (default 2 for uniqueness checks).

    Stops early once *limit* solutions are found. Does not mutate *grid*.
    """
    if limit < 1:
        raise ValueError("limit must be >= 1")
    if not clues_are_consistent(grid):
        return 0
    working = copy_grid(grid)
    found = 0

    def _search() -> bool:
        nonlocal found
        empty = _select_empty(working)
        if empty is None:
            found += 1
            return found >= limit
        row, col = empty
        opts = candidates(working, row, col)
        if not opts:
            return False
        for digit in opts:
            working[row][col] = digit
            if _search():
                return True
            working[row][col] = 0
        return False

    _search()
    return found


def has_unique_solution(grid: Grid) -> bool:
    """Return True iff the puzzle has exactly one valid completion."""
    return count_solutions(grid, limit=2) == 1
