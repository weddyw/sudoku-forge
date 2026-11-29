"""Mathematically correct teaching grids for naked / hidden singles."""

from __future__ import annotations

from dataclasses import dataclass

from puzzle_publishing_studio.sudoku.grid import Grid, candidates, copy_grid


@dataclass(frozen=True)
class TeachingExample:
    title: str
    explanation: str
    grid: Grid
    highlight: tuple[int, int]  # cell to emphasize (row, col)
    answer: int


def naked_single_example() -> TeachingExample:
    """Row nearly complete: the empty cell is a naked single of 9."""
    grid: Grid = [
        [1, 2, 3, 4, 5, 6, 7, 8, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
    ]
    opts = candidates(grid, 0, 8)
    assert opts == {9}, opts
    return TeachingExample(
        title="Naked Single",
        explanation=(
            "In the first row, eight digits are already placed. The empty cell "
            "has only one candidate — 9 — so it must be 9."
        ),
        grid=grid,
        highlight=(0, 8),
        answer=9,
    )


def hidden_single_example() -> TeachingExample:
    """Digit 5 can appear in only one empty cell of the top row (hidden single)."""
    # Top row empties at cols 1, 4, 7. Place 5 in columns 1 and 4 (other rows)
    # so only column 7 remains available for 5 in row 0.
    grid: Grid = [
        [1, 0, 2, 3, 0, 4, 6, 0, 7],
        [0, 5, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 5, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
    ]
    # Verify hidden single: among empty cells in row 0, only (0,7) accepts 5.
    empties = [(0, c) for c in range(9) if grid[0][c] == 0]
    can_hold_five = [cell for cell in empties if 5 in candidates(grid, *cell)]
    assert can_hold_five == [(0, 7)], can_hold_five
    assert candidates(grid, 0, 7)  # still has other candidates; 5 is hidden
    return TeachingExample(
        title="Hidden Single",
        explanation=(
            "Look at the top row. The digit 5 cannot go in the first or second "
            "empty cell because those columns already contain a 5. The only "
            "remaining place for 5 in that row is the highlighted cell."
        ),
        grid=grid,
        highlight=(0, 7),
        answer=5,
    )


def verified_teaching_examples() -> tuple[TeachingExample, TeachingExample]:
    naked = naked_single_example()
    hidden = hidden_single_example()
    # Sanity: placing the naked single answer is consistent.
    g = copy_grid(naked.grid)
    r, c = naked.highlight
    g[r][c] = naked.answer
    assert candidates(naked.grid, r, c) == {naked.answer}
    return naked, hidden
