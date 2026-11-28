"""9×9 Sudoku grid helpers and basic constraint checks."""

from __future__ import annotations

from typing import Iterable

SIZE = 9
BOX = 3
DIGITS = range(1, SIZE + 1)

Grid = list[list[int]]


def empty_grid() -> Grid:
    """Return a blank 9×9 grid filled with zeros."""
    return [[0 for _ in range(SIZE)] for _ in range(SIZE)]


def copy_grid(grid: Grid) -> Grid:
    """Deep-copy a grid."""
    return [row[:] for row in grid]


def clue_count(grid: Grid) -> int:
    """Count non-zero cells (given clues)."""
    return sum(1 for row in grid for cell in row if cell != 0)


def is_valid_shape(grid: Grid) -> bool:
    """Return True if *grid* is a 9×9 matrix of integers in 0..9."""
    if len(grid) != SIZE:
        return False
    for row in grid:
        if len(row) != SIZE:
            return False
        for cell in row:
            if not isinstance(cell, int) or cell < 0 or cell > SIZE:
                return False
    return True


def _box_origin(row: int, col: int) -> tuple[int, int]:
    return (row // BOX) * BOX, (col // BOX) * BOX


def is_safe(grid: Grid, row: int, col: int, digit: int) -> bool:
    """Return True if *digit* can be placed at (row, col) without conflicts."""
    if digit in grid[row]:
        return False
    if any(grid[r][col] == digit for r in range(SIZE)):
        return False
    br, bc = _box_origin(row, col)
    for r in range(br, br + BOX):
        for c in range(bc, bc + BOX):
            if grid[r][c] == digit:
                return False
    return True


def clues_are_consistent(grid: Grid) -> bool:
    """Return True if all filled cells obey Sudoku constraints with each other."""
    for r in range(SIZE):
        for c in range(SIZE):
            digit = grid[r][c]
            if digit == 0:
                continue
            # Row peers (excluding self)
            if any(grid[r][cc] == digit for cc in range(SIZE) if cc != c):
                return False
            # Column peers
            if any(grid[rr][c] == digit for rr in range(SIZE) if rr != r):
                return False
            # Box peers
            br, bc = _box_origin(r, c)
            for rr in range(br, br + BOX):
                for cc in range(bc, bc + BOX):
                    if (rr, cc) != (r, c) and grid[rr][cc] == digit:
                        return False
    return True


def candidates(grid: Grid, row: int, col: int) -> set[int]:
    """Return the set of legal digits for an empty cell."""
    if grid[row][col] != 0:
        return set()
    return {d for d in DIGITS if is_safe(grid, row, col, d)}


def find_empty(grid: Grid) -> tuple[int, int] | None:
    """Return the next empty cell coordinates, or None if the grid is full."""
    for r in range(SIZE):
        for c in range(SIZE):
            if grid[r][c] == 0:
                return r, c
    return None


def iter_unit_cells(kind: str, index: int) -> Iterable[tuple[int, int]]:
    """Yield cell coordinates for a row, column, or box unit.

    kind: 'row' | 'col' | 'box'
    index: 0..8
    """
    if kind == "row":
        for c in range(SIZE):
            yield index, c
    elif kind == "col":
        for r in range(SIZE):
            yield r, index
    elif kind == "box":
        br = (index // BOX) * BOX
        bc = (index % BOX) * BOX
        for r in range(br, br + BOX):
            for c in range(bc, bc + BOX):
                yield r, c
    else:
        raise ValueError(f"Unknown unit kind: {kind!r}")


def is_complete_solution(grid: Grid) -> bool:
    """Return True if *grid* is a fully filled valid Sudoku solution."""
    if not is_valid_shape(grid):
        return False
    if any(cell == 0 for row in grid for cell in row):
        return False
    for i in range(SIZE):
        row_vals = [grid[i][c] for c in range(SIZE)]
        col_vals = [grid[r][i] for r in range(SIZE)]
        if sorted(row_vals) != list(DIGITS) or sorted(col_vals) != list(DIGITS):
            return False
        box_vals = [grid[r][c] for r, c in iter_unit_cells("box", i)]
        if sorted(box_vals) != list(DIGITS):
            return False
    return True


def grids_equal(a: Grid, b: Grid) -> bool:
    """Return True if two grids are identical."""
    return a == b


def grid_fingerprint(grid: Grid) -> str:
    """Stable string fingerprint for duplicate detection."""
    return "".join(str(cell) for row in grid for cell in row)
