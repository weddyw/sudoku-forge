"""Print-ready PDF publishing for Sudoku interiors."""

from puzzle_publishing_studio.publishing.book_spec import BookSpec, default_book_spec
from puzzle_publishing_studio.publishing.pdf_builder import build_book_pdf
from puzzle_publishing_studio.publishing.qa import run_pdf_qa, write_qa_report

__all__ = [
    "BookSpec",
    "build_book_pdf",
    "default_book_spec",
    "run_pdf_qa",
    "write_qa_report",
]
