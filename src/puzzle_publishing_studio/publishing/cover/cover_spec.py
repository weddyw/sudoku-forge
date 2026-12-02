"""Configurable paperback cover specification."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from puzzle_publishing_studio.publishing.book_spec import (
    DEFAULT_AUTHOR_PEN_NAME,
    DEFAULT_FONT_DIR,
    REPO_ROOT,
)


TEAL = (0x0F / 255.0, 0x4C / 255.0, 0x5C / 255.0)  # #0F4C5C
CREAM = (0xFF / 255.0, 0xF6 / 255.0, 0xE8 / 255.0)  # #FFF6E8
WHITE = (1.0, 1.0, 1.0)


@dataclass
class CoverColors:
    teal: tuple[float, float, float] = TEAL
    cream: tuple[float, float, float] = CREAM
    white: tuple[float, float, float] = WHITE


@dataclass
class CoverCopy:
    front_line1: str = "Big & Easy"
    front_sudoku: str = "SUDOKU"
    front_line3: str = "for Seniors"
    subtitle: str = (
        "100 Large-Print Puzzles for Beginners with Easy-to-Read Solutions"
    )
    subtitle_line1: str = "100 Large-Print Puzzles for Beginners"
    subtitle_line2: str = "with Easy-to-Read Solutions"
    large_print_badge: str = "LARGE PRINT"
    back_headline: str = "Relax. Solve. Enjoy."
    back_intro: str = (
        "Enjoy 100 easy Sudoku puzzles designed with comfort and readability "
        "in mind. With large numbers, spacious grids and helpful beginner "
        "instructions, you can enjoy each puzzle at your own pace."
    )
    back_benefits: tuple[str, ...] = (
        "100 easy, large-print Sudoku puzzles",
        "One puzzle per page with plenty of writing space",
        "Illustrated instructions for beginners",
        "Complete, easy-to-read solutions",
        "A thoughtful gift for puzzle lovers",
    )
    back_closing: str = "Take your time. Solve a little every day."
    spine_title: str = "BIG & EASY SUDOKU"
    # Optional imprint on the spine; empty by default (title only).
    spine_brand: str = ""


@dataclass
class CoverSpec:
    title: str = "Big & Easy Sudoku for Seniors"
    subtitle: str = (
        "100 Large-Print Puzzles for Beginners with Easy-to-Read Solutions"
    )
    # Optional publishing imprint for future books.
    brand: str | None = None
    # Public author pen name (configurable for future books).
    author: str | None = DEFAULT_AUTHOR_PEN_NAME
    trim_width_in: float = 8.5
    trim_height_in: float = 11.0
    paper: str = "white"
    ink: str = "black"
    finish: str = "matte"
    selling_price: str = "$11.99"
    isbn_note: str = "Free KDP ISBN"
    colors: CoverColors = field(default_factory=CoverColors)
    copy: CoverCopy = field(default_factory=CoverCopy)
    font_dir: Path = field(default_factory=lambda: DEFAULT_FONT_DIR)
    inventory_path: Path = field(
        default_factory=lambda: REPO_ROOT / "output" / "sudoku_book_100.json"
    )
    interior_pdf: Path = field(
        default_factory=lambda: REPO_ROOT / "output" / "sudoku_book_100_final.pdf"
    )
    # Index (1-based) of inventory puzzle used as the cover grid demo
    cover_puzzle_id: int = 1

    def validate(self) -> None:
        if self.cover_puzzle_id < 1:
            raise ValueError("cover_puzzle_id must be >= 1")
        if self.brand is not None and not str(self.brand).strip():
            raise ValueError("brand, when set, must be non-empty")
