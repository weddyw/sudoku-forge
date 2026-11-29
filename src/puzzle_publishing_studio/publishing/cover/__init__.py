"""Paperback cover generation for Amazon KDP."""

from puzzle_publishing_studio.publishing.cover.cover_builder import build_cover_pdf
from puzzle_publishing_studio.publishing.cover.cover_qa import run_cover_qa, write_cover_qa_report
from puzzle_publishing_studio.publishing.cover.cover_spec import CoverSpec
from puzzle_publishing_studio.publishing.cover.dimensions import (
    CoverDimensions,
    calculate_cover_dimensions,
    read_interior_page_count,
)

__all__ = [
    "CoverDimensions",
    "CoverSpec",
    "build_cover_pdf",
    "calculate_cover_dimensions",
    "read_interior_page_count",
    "run_cover_qa",
    "write_cover_qa_report",
]
