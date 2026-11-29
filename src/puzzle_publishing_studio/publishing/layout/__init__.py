"""Reusable PDF layout components."""

from puzzle_publishing_studio.publishing.layout.geometry import PageGeometry, page_geometry
from puzzle_publishing_studio.publishing.layout.grid_drawing import draw_sudoku_grid
from puzzle_publishing_studio.publishing.layout.metrics import (
    format_puzzle_number,
    puzzle_page_layout,
    solution_page_layout,
)

__all__ = [
    "PageGeometry",
    "draw_sudoku_grid",
    "format_puzzle_number",
    "page_geometry",
    "puzzle_page_layout",
    "solution_page_layout",
]
