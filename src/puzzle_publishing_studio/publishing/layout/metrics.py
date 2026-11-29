"""Shared layout metrics for puzzle/solution pages (builder + QA)."""

from __future__ import annotations

from dataclasses import dataclass

from puzzle_publishing_studio.core.exceptions import GenerationError
from puzzle_publishing_studio.publishing.book_spec import BookSpec
from puzzle_publishing_studio.publishing.layout.geometry import PageGeometry


@dataclass(frozen=True)
class PuzzlePageLayout:
    header_text: str
    difficulty_text: str
    header_baseline_y: float
    difficulty_baseline_y: float
    grid_x: float
    grid_y: float
    grid_size: float
    notes_line_ys: tuple[float, ...]
    notes_label_y: float


@dataclass(frozen=True)
class SolutionBlockLayout:
    puzzle_id: int
    label: str
    label_baseline_y: float
    grid_x: float
    grid_y: float
    grid_size: float


@dataclass(frozen=True)
class SolutionPageLayout:
    page_title: str
    title_baseline_y: float
    blocks: tuple[SolutionBlockLayout, ...]


def format_puzzle_number(puzzle_id: int) -> str:
    return f"Puzzle {puzzle_id:03d}"


def puzzle_page_layout(
    spec: BookSpec,
    geo: PageGeometry,
    puzzle_id: int,
) -> PuzzlePageLayout:
    """Compute centered heading + raised grid + notes lines for a puzzle page."""
    header = format_puzzle_number(puzzle_id)
    difficulty = "Easy"
    header_size = spec.typography.puzzle_header_pt
    diff_size = spec.typography.difficulty_pt
    _assert_min(spec, header_size, "puzzle header")
    _assert_min(spec, diff_size, "difficulty label")

    top = geo.content_bottom + geo.content_height
    header_baseline = top - header_size
    difficulty_baseline = header_baseline - (diff_size + 6)
    gap_after_difficulty = 12.0
    grid_top = difficulty_baseline - gap_after_difficulty

    grid_size = min(spec.grid_size_in * 72.0, geo.content_width)

    # Reserve space for 2–3 notes lines under the grid; keep the grid high.
    notes_band = 64.0  # fits three 18pt-spaced lines
    grid_y = geo.content_bottom + notes_band
    if grid_y + grid_size > grid_top + 0.5:
        # Fall back to a slightly tighter notes band (still ≥2 lines)
        notes_band = 48.0
        grid_y = geo.content_bottom + notes_band
    if grid_y + grid_size > grid_top + 0.5:
        raise GenerationError(
            f"Puzzle grid does not fit on page {geo.page_number} with headings and notes"
        )

    grid_x = geo.content_left + (geo.content_width - grid_size) / 2.0

    # Place notes lines between the bottom margin and the grid.
    low = geo.content_bottom + 18.0
    high = grid_y - 8.0
    span = high - low
    if span < 36:
        raise GenerationError(
            f"Could not place at least two notes lines on page {geo.page_number}"
        )
    line_count = 3 if span >= 54 else 2
    step = span / (line_count + 1)
    line_ys = tuple(high - step * (i + 1) for i in range(line_count))

    return PuzzlePageLayout(
        header_text=header,
        difficulty_text=difficulty,
        header_baseline_y=header_baseline,
        difficulty_baseline_y=difficulty_baseline,
        grid_x=grid_x,
        grid_y=grid_y,
        grid_size=grid_size,
        notes_line_ys=line_ys,
        notes_label_y=line_ys[0] + 8,
    )


def solution_page_layout(
    spec: BookSpec,
    geo: PageGeometry,
    entries: list[tuple[int, object]],
) -> SolutionPageLayout:
    """Two (or fewer) solution blocks with centered labels and improved spacing."""
    title = "Solutions"
    title_size = spec.typography.header_pt
    label_size = spec.typography.solution_label_pt
    _assert_min(spec, title_size, "solutions heading")
    _assert_min(spec, label_size, "solution label")
    _assert_min(spec, spec.typography.solution_digit_pt, "solution digit")

    top = geo.content_bottom + geo.content_height
    title_baseline = top - title_size
    n = max(len(entries), 1)
    gap_between_blocks = 22.0
    after_title = 14.0
    label_to_grid = 8.0

    # Vertical budget under the page title for n labels + n grids + gaps.
    available = title_baseline - after_title - geo.content_bottom
    chrome = n * (label_size + label_to_grid) + max(n - 1, 0) * gap_between_blocks
    grid_size = min(geo.content_width * 0.78, (available - chrome) / n)
    if grid_size < 190:
        raise GenerationError(
            f"Solution grids cannot fit on page {geo.page_number} at required font sizes"
        )

    blocks: list[SolutionBlockLayout] = []
    cursor = title_baseline - after_title
    for puzzle_id, _item in entries:
        label = format_puzzle_number(int(puzzle_id))
        label_baseline = cursor - label_size
        grid_y = label_baseline - label_to_grid - grid_size
        if grid_y + 0.5 < geo.content_bottom:
            raise GenerationError(
                f"Solution content overflows margins on page {geo.page_number}"
            )
        grid_x = geo.content_left + (geo.content_width - grid_size) / 2.0
        blocks.append(
            SolutionBlockLayout(
                puzzle_id=int(puzzle_id),
                label=label,
                label_baseline_y=label_baseline,
                grid_x=grid_x,
                grid_y=grid_y,
                grid_size=grid_size,
            )
        )
        cursor = grid_y - gap_between_blocks

    return SolutionPageLayout(
        page_title=title,
        title_baseline_y=title_baseline,
        blocks=tuple(blocks),
    )


def _assert_min(spec: BookSpec, size: float, label: str) -> None:
    if size + 1e-9 < spec.typography.minimum_pt:
        raise GenerationError(
            f"{label} font size {size} pt is below configured minimum "
            f"{spec.typography.minimum_pt} pt; refusing to shrink silently"
        )
