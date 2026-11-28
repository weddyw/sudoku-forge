"""Generate valid Sudoku solution grids and easy unique puzzles."""

from __future__ import annotations

import random
from dataclasses import dataclass

from puzzle_publishing_studio.core.exceptions import (
    GenerationLimitExceeded,
    PuzzleValidationError,
)
from puzzle_publishing_studio.sudoku.fingerprints import (
    canonical_fingerprint,
    exact_fingerprint,
)
from puzzle_publishing_studio.sudoku.grid import (
    BOX,
    DIGITS,
    SIZE,
    Grid,
    clue_count,
    copy_grid,
    empty_grid,
    is_complete_solution,
    is_safe,
)
from puzzle_publishing_studio.sudoku.solvers.backtracking import (
    has_unique_solution,
    solve,
)
from puzzle_publishing_studio.sudoku.solvers.logical import (
    LogicalStats,
    is_logically_solvable,
    logical_solve_with_stats,
)


@dataclass(frozen=True)
class PuzzleResult:
    """A generated puzzle with its solution and validation metadata."""

    puzzle: Grid
    solution: Grid
    clue_count: int
    unique_solution: bool
    logical_solvable: bool
    solution_matches: bool
    logical_stats: LogicalStats = LogicalStats()
    exact_fingerprint: str = ""
    canonical_fingerprint: str = ""

    @property
    def is_valid(self) -> bool:
        return (
            self.unique_solution
            and self.logical_solvable
            and self.solution_matches
        )


def generate_solution(
    rng: random.Random | None = None,
    *,
    max_attempts: int = 50,
) -> Grid:
    """Generate a randomized, fully valid 9×9 Sudoku solution.

    Strategy: fill the three diagonal 3×3 boxes independently (they share no
    constraints), then complete the grid with randomized backtracking.
    """
    rng = rng or random.Random()
    for _attempt in range(1, max_attempts + 1):
        grid = empty_grid()
        _fill_diagonal_boxes(grid, rng)
        if _fill_remaining(grid, rng):
            if not is_complete_solution(grid):
                continue
            return grid
    raise GenerationLimitExceeded(
        f"Failed to generate a solution grid after {max_attempts} attempts"
    )


def _fill_diagonal_boxes(grid: Grid, rng: random.Random) -> None:
    for box in range(0, SIZE, BOX):
        digits = list(DIGITS)
        rng.shuffle(digits)
        i = 0
        for r in range(box, box + BOX):
            for c in range(box, box + BOX):
                grid[r][c] = digits[i]
                i += 1


def _fill_remaining(grid: Grid, rng: random.Random) -> bool:
    """Backtracking fill with randomized digit order. Mutates *grid*."""
    for r in range(SIZE):
        for c in range(SIZE):
            if grid[r][c] != 0:
                continue
            digits = list(DIGITS)
            rng.shuffle(digits)
            for digit in digits:
                if is_safe(grid, r, c, digit):
                    grid[r][c] = digit
                    if _fill_remaining(grid, rng):
                        return True
                    grid[r][c] = 0
            return False
    return True


def generate_puzzle(
    rng: random.Random | None = None,
    *,
    target_clues: int = 36,
    min_clues: int = 30,
    max_clues: int | None = None,
    max_removal_attempts: int = 200,
    solution: Grid | None = None,
) -> PuzzleResult:
    """Create an easy Sudoku puzzle by removing clues from a solution.

    Only cells whose removal preserves both uniqueness (backtracking) and
    logical solvability (naked/hidden singles) are kept removed. The process
    stops once *target_clues* is reached or no further safe removals exist.

    If *max_clues* is set and the finished puzzle still has more clues than
    allowed, generation fails — the easy-only / uniqueness gates are never
    relaxed to force a lower clue count.

    Raises:
        GenerationLimitExceeded: if a usable puzzle cannot be produced.
        PuzzleValidationError: if the final puzzle fails validation.
        ValueError: on invalid configuration.
    """
    if max_clues is None:
        max_clues = SIZE * SIZE
    if not (min_clues <= target_clues <= max_clues <= SIZE * SIZE):
        raise ValueError(
            f"Require 17 <= min_clues ({min_clues}) <= target_clues "
            f"({target_clues}) <= max_clues ({max_clues}) <= {SIZE * SIZE}"
        )
    if min_clues < 17:
        raise ValueError("min_clues must be >= 17")

    rng = rng or random.Random()
    solution = copy_grid(solution) if solution is not None else generate_solution(rng)
    if not is_complete_solution(solution):
        raise PuzzleValidationError("Provided solution grid is not a valid Sudoku")

    puzzle = copy_grid(solution)
    positions = [(r, c) for r in range(SIZE) for c in range(SIZE)]
    rng.shuffle(positions)

    removals = 0
    for row, col in positions:
        if clue_count(puzzle) <= target_clues:
            break
        if removals >= max_removal_attempts:
            break

        saved = puzzle[row][col]
        if saved == 0:
            continue

        puzzle[row][col] = 0
        removals += 1

        if clue_count(puzzle) < min_clues:
            puzzle[row][col] = saved
            continue

        if not has_unique_solution(puzzle):
            puzzle[row][col] = saved
            continue

        if not is_logically_solvable(puzzle):
            puzzle[row][col] = saved
            continue

    result = _validate_puzzle(puzzle, solution)
    if not result.is_valid:
        raise PuzzleValidationError(
            "Generated puzzle failed validation: "
            f"unique={result.unique_solution}, "
            f"logical={result.logical_solvable}, "
            f"match={result.solution_matches}"
        )
    if result.clue_count < min_clues:
        raise GenerationLimitExceeded(
            f"Puzzle clue count {result.clue_count} fell below min_clues={min_clues}"
        )
    if result.clue_count > max_clues:
        raise GenerationLimitExceeded(
            f"Puzzle clue count {result.clue_count} exceeds max_clues={max_clues}; "
            "refusing to relax uniqueness or easy-only constraints"
        )
    return result


def _validate_puzzle(puzzle: Grid, solution: Grid) -> PuzzleResult:
    unique = has_unique_solution(puzzle)
    logical_result = logical_solve_with_stats(puzzle)
    logical = logical_result.solved
    solved = solve(puzzle)
    matches = solved is not None and solved == solution
    if logical and logical_result.grid is not None and logical_result.grid != solution:
        matches = False
    exact = exact_fingerprint(puzzle)
    canonical = canonical_fingerprint(puzzle)
    return PuzzleResult(
        puzzle=copy_grid(puzzle),
        solution=copy_grid(solution),
        clue_count=clue_count(puzzle),
        unique_solution=unique,
        logical_solvable=logical,
        solution_matches=matches,
        logical_stats=logical_result.stats,
        exact_fingerprint=exact,
        canonical_fingerprint=canonical,
    )
