"""Configurable book specification for Sudoku interiors."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONTENT_DIR = REPO_ROOT / "content" / "front_matter"
DEFAULT_FONT_DIR = REPO_ROOT / "assets" / "fonts"
DEFAULT_INVENTORY_PATH = REPO_ROOT / "output" / "sudoku_book_100.json"

# Locked interior page count for the 100-puzzle final product.
LOCKED_INTERIOR_PAGE_COUNT = 154
LOCKED_PUZZLE_COUNT = 100
# Public-facing author pen name (configurable per book; not a legal name).
DEFAULT_AUTHOR_PEN_NAME = "Ellis Ponderlane"


@dataclass
class TypographySpec:
    body_pt: float = 18.0
    minimum_pt: float = 16.0
    title_pt: float = 32.0
    subtitle_pt: float = 18.0
    puzzle_digit_pt: float = 30.0
    solution_digit_pt: float = 18.0
    header_pt: float = 18.0  # "Solutions" page title
    puzzle_header_pt: float = 26.0  # centered "Puzzle 001"
    difficulty_pt: float = 16.0
    solution_label_pt: float = 16.0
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
class FooterSpec:
    """KDP-compliant folio (page-number) band inside the bottom margin.

    Live folio glyphs must stay within this band:
    - above ``min_edge_clearance_in`` from the trim edge
    - at or below the content box (``margins.bottom_in``)
    """

    min_edge_clearance_in: float = 0.25


@dataclass
class BookSpec:
    title: str = "Big & Easy Sudoku for Seniors"
    subtitle_template: str = (
        "{puzzle_count} Large-Print Puzzles for Beginners with Easy-to-Read Solutions"
    )
    # Optional publishing imprint for future books (unset for this product).
    brand: str | None = None
    publisher: str | None = None
    # Public author pen name (configurable). Copyright holder remains separate
    # and optional — never invent a legal name when unset.
    author: str | None = DEFAULT_AUTHOR_PEN_NAME
    copyright_holder: str | None = None
    copyright_year: int | None = None
    isbn: str | None = None
    footer: FooterSpec = field(default_factory=FooterSpec)
    # Target spacing between handwriting lines on puzzle pages (inches).
    notes_line_spacing_in: float = 0.3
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
    # Physical pages 1–2 (title, copyright) omit printed page numbers.
    suppress_page_numbers_on: tuple[int, ...] = (1, 2)
    inventory_path: Path = field(default_factory=lambda: DEFAULT_INVENTORY_PATH)

    @property
    def subtitle(self) -> str:
        return self.subtitle_template.format(puzzle_count=self.puzzle_count)

    @property
    def page_width_pt(self) -> float:
        return self.trim_width_in * 72.0

    @property
    def page_height_pt(self) -> float:
        return self.trim_height_in * 72.0

    @property
    def puzzle_pages(self) -> int:
        return self.puzzle_count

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
        if (
            self.puzzle_count == LOCKED_PUZZLE_COUNT
            and self.expected_page_count != LOCKED_INTERIOR_PAGE_COUNT
        ):
            raise ValueError(
                f"100-puzzle book must lock at {LOCKED_INTERIOR_PAGE_COUNT} pages, "
                f"got {self.expected_page_count}"
            )
        if self.footer.min_edge_clearance_in <= 0:
            raise ValueError("footer.min_edge_clearance_in must be > 0")
        if self.footer.min_edge_clearance_in >= self.margins.bottom_in:
            raise ValueError("footer clearance must be less than bottom margin")
        ty = self.typography
        if ty.minimum_pt < 16:
            raise ValueError("minimum font size must be at least 16 pt")
        for label, size in (
            ("body", ty.body_pt),
            ("title", ty.title_pt),
            ("subtitle", ty.subtitle_pt),
            ("puzzle digits", ty.puzzle_digit_pt),
            ("solution digits", ty.solution_digit_pt),
            ("header", ty.header_pt),
            ("puzzle header", ty.puzzle_header_pt),
            ("difficulty", ty.difficulty_pt),
            ("solution label", ty.solution_label_pt),
        ):
            if size < ty.minimum_pt:
                raise ValueError(f"{label} cannot be below minimum font size")
        if not (24 <= ty.puzzle_header_pt <= 28):
            raise ValueError("puzzle_header_pt should be in the 24–28 pt range")
        if ty.thin_line_pt < 0.75:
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
