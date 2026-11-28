"""Logical Sudoku solver using naked singles and hidden singles only.

This solver never guesses. Puzzles it can complete are classified as easy.
"""

from __future__ import annotations

from puzzle_publishing_studio.sudoku.grid import (
    DIGITS,
    SIZE,
    Grid,
    candidates,
    clues_are_consistent,
    copy_grid,
    find_empty,
    iter_unit_cells,
)


def _apply_naked_singles(grid: Grid) -> bool:
    """Fill any cell that has exactly one candidate. Return True if progress."""
    progressed = False
    for r in range(SIZE):
        for c in range(SIZE):
            if grid[r][c] != 0:
                continue
            opts = candidates(grid, r, c)
            if len(opts) == 1:
                grid[r][c] = next(iter(opts))
                progressed = True
            elif len(opts) == 0:
                # Contradiction — leave grid as-is; caller will detect failure.
                return False
    return progressed


def _apply_hidden_singles(grid: Grid) -> bool:
    """Place digits that appear in only one cell of a unit. Return True if progress."""
    progressed = False
    for kind in ("row", "col", "box"):
        for index in range(SIZE):
            # digit -> list of empty cells where it can go
            placements: dict[int, list[tuple[int, int]]] = {d: [] for d in DIGITS}
            for r, c in iter_unit_cells(kind, index):
                if grid[r][c] != 0:
                    continue
                for digit in candidates(grid, r, c):
                    placements[digit].append((r, c))
            for digit, cells in placements.items():
                if len(cells) == 1:
                    r, c = cells[0]
                    if grid[r][c] == 0:
                        grid[r][c] = digit
                        progressed = True
    return progressed


def logical_solve(grid: Grid) -> Grid | None:
    """Attempt to solve *grid* using only naked/hidden singles.

    Returns a completed grid on success, or None if the technique set is
    insufficient (or the puzzle is contradictory). Input is not mutated.
    """
    if not clues_are_consistent(grid):
        return None
    working = copy_grid(grid)
    while True:
        if find_empty(working) is None:
            return working

        # Detect immediate contradictions before applying techniques.
        stuck_contradiction = False
        for r in range(SIZE):
            for c in range(SIZE):
                if working[r][c] == 0 and not candidates(working, r, c):
                    stuck_contradiction = True
                    break
            if stuck_contradiction:
                break
        if stuck_contradiction:
            return None

        progressed = _apply_naked_singles(working)
        if find_empty(working) is None:
            return working
        progressed = _apply_hidden_singles(working) or progressed
        if not progressed:
            return None


def is_logically_solvable(grid: Grid) -> bool:
    """Return True if naked/hidden singles alone can fully solve the puzzle."""
    return logical_solve(grid) is not None
