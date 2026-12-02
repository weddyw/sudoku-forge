"""Logical Sudoku solver using naked singles and hidden singles only.

This solver never guesses. Puzzles it can complete are classified as easy.
"""

from __future__ import annotations

from dataclasses import dataclass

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


@dataclass(frozen=True)
class LogicalStats:
    """Counts of logical placements performed while solving."""

    naked_singles: int = 0
    hidden_singles: int = 0
    total_steps: int = 0
    solved: bool = False

    def as_dict(self) -> dict[str, int | bool]:
        return {
            "naked_singles": self.naked_singles,
            "hidden_singles": self.hidden_singles,
            "total_steps": self.total_steps,
            "solved": self.solved,
        }


@dataclass
class LogicalSolveResult:
    """Outcome of a logical solve attempt."""

    grid: Grid | None
    stats: LogicalStats

    @property
    def solved(self) -> bool:
        return self.grid is not None


def _apply_naked_singles(grid: Grid) -> int:
    """Fill naked singles. Return number of cells filled (0 if none/contradiction)."""
    filled = 0
    contradiction = False
    placements: list[tuple[int, int, int]] = []
    for r in range(SIZE):
        for c in range(SIZE):
            if grid[r][c] != 0:
                continue
            opts = candidates(grid, r, c)
            if len(opts) == 0:
                contradiction = True
                break
            if len(opts) == 1:
                placements.append((r, c, next(iter(opts))))
        if contradiction:
            break
    if contradiction:
        return -1
    for r, c, digit in placements:
        if grid[r][c] == 0:
            grid[r][c] = digit
            filled += 1
    return filled


def _apply_hidden_singles(grid: Grid) -> int:
    """Place hidden singles. Return number of cells filled."""
    filled = 0
    for kind in ("row", "col", "box"):
        for index in range(SIZE):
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
                        filled += 1
    return filled


def logical_solve_with_stats(grid: Grid) -> LogicalSolveResult:
    """Solve with naked/hidden singles and return placement statistics."""
    if not clues_are_consistent(grid):
        return LogicalSolveResult(grid=None, stats=LogicalStats())

    working = copy_grid(grid)
    naked = 0
    hidden = 0

    while True:
        if find_empty(working) is None:
            stats = LogicalStats(
                naked_singles=naked,
                hidden_singles=hidden,
                total_steps=naked + hidden,
                solved=True,
            )
            return LogicalSolveResult(grid=working, stats=stats)

        stuck_contradiction = False
        for r in range(SIZE):
            for c in range(SIZE):
                if working[r][c] == 0 and not candidates(working, r, c):
                    stuck_contradiction = True
                    break
            if stuck_contradiction:
                break
        if stuck_contradiction:
            return LogicalSolveResult(
                grid=None,
                stats=LogicalStats(
                    naked_singles=naked,
                    hidden_singles=hidden,
                    total_steps=naked + hidden,
                    solved=False,
                ),
            )

        n = _apply_naked_singles(working)
        if n < 0:
            return LogicalSolveResult(
                grid=None,
                stats=LogicalStats(
                    naked_singles=naked,
                    hidden_singles=hidden,
                    total_steps=naked + hidden,
                    solved=False,
                ),
            )
        naked += n
        if find_empty(working) is None:
            stats = LogicalStats(
                naked_singles=naked,
                hidden_singles=hidden,
                total_steps=naked + hidden,
                solved=True,
            )
            return LogicalSolveResult(grid=working, stats=stats)

        h = _apply_hidden_singles(working)
        hidden += h
        if n == 0 and h == 0:
            return LogicalSolveResult(
                grid=None,
                stats=LogicalStats(
                    naked_singles=naked,
                    hidden_singles=hidden,
                    total_steps=naked + hidden,
                    solved=False,
                ),
            )


def logical_solve(grid: Grid) -> Grid | None:
    """Attempt to solve *grid* using only naked/hidden singles."""
    return logical_solve_with_stats(grid).grid


def is_logically_solvable(grid: Grid) -> bool:
    """Return True if naked/hidden singles alone can fully solve the puzzle."""
    return logical_solve(grid) is not None
