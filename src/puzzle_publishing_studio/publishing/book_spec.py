"""Configurable book specification for Sudoku interiors."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONTENT_DIR = REPO_ROOT / "content" / "front_matter"
DEFAULT_FONT_DIR = REPO_ROOT / "assets" / "fonts"


@dataclass
class TypographySpec:
    body_pt: float = 18.0
    minimum_pt: float = 16.0
    title_pt: float = 28.0
    subtitle_pt: float = 18.0
    puzzle_digit_pt: float = 30.0
    solution_digit_pt: float = 16.0
    header_pt: float = 16.0
    thin_line_pt: float = 0.75
    thick_line_pt: float = 2.2


@dataclass
class MarginSpec:
    """Margins in inches. Inside/outside are mirrored for odd/even pages."""

    inside_in: float = 0.75
    outside_in: float = 0.625
    top_in: float = 0.75
    bottom_in: float = 0.75


@dataclass
class BookSpec:
    title: str = "Big & Easy Sudoku for Seniors"
    subtitle: str = (
        "100 Large-Print Puzzles for Beginners with Easy-to-Read Solutions"
    )
    publisher: str | None = None
    trim_width_in: float = 8.5
    trim_height_in: float = 11.0
    puzzle_count: int = 100
    front_matter_pages: int = 4
    puzzles_per_page: int = 1
    solutions_per_page: int = 2
    grid_size_in: float = 7.0
    margins: MarginSpec = field(default_factory=MarginSpec)
    typography: TypographySpec = field(default_factory=TypographySpec)
    content_dir: Path = field(default_factory=lambda: DEFAULT_CONTENT_DIR)
    font_dir: Path = field(default_factory=lambda: DEFAULT_FONT_DIR)
    seed: int = 424242
    target_clues: int = 36
    min_clues: int = 30
    max_clues: int = 45
    book_id: str = "sudoku-book-100"

    @property
    def page_width_pt(self) -> float:
        return self.trim_width_in * 72.0

    @property
    def page_height_pt(self) -> float:
        return self.trim_height_in * 72.0

    @property
    def puzzle_pages(self) -> int:
        return self.puzzle_count  # one puzzle per page

    @property
    def solution_pages(self) -> int:
        return (self.puzzle_count + self.solutions_per_page - 1) // self.solutions_per_page

    @property
    def expected_page_count(self) -> int:
        return self.front_matter_pages + self.puzzle_pages + self.solution_pages

    def validate(self) -> None:
        if self.puzzle_count < 1:
            raise ValueError("puzzle_count must be >= 1")
        if self.puzzles_per_page != 1:
            raise ValueError("Phase 2 supports exactly one puzzle per page")
        if self.solutions_per_page < 1:
            raise ValueError("solutions_per_page must be >= 1")
        if self.typography.minimum_pt < 16:
            raise ValueError("minimum font size must be at least 16 pt")
        if self.typography.body_pt < self.typography.minimum_pt:
            raise ValueError("body text cannot be below minimum font size")
        if self.typography.puzzle_digit_pt < self.typography.minimum_pt:
            raise ValueError("puzzle digits cannot be below minimum font size")
        if self.typography.solution_digit_pt < self.typography.minimum_pt:
            raise ValueError("solution digits cannot be below minimum font size")
        if self.typography.thin_line_pt < 0.75:
            raise ValueError("thin grid lines must be at least 0.75 pt")
        usable_width = self.trim_width_in - self.margins.inside_in - self.margins.outside_in
        if self.grid_size_in > usable_width + 1e-6:
            raise ValueError(
                f"grid_size_in ({self.grid_size_in}) exceeds usable width ({usable_width:.3f})"
            )


def default_book_spec(**overrides: object) -> BookSpec:
    spec = BookSpec(**overrides)  # type: ignore[arg-type]
    spec.validate()
    return spec
