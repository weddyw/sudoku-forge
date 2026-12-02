"""Regression tests for Phase 2.1 professional layout refinements."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from puzzle_publishing_studio.publishing.book_spec import default_book_spec
from puzzle_publishing_studio.publishing.layout.metrics import format_puzzle_number
from puzzle_publishing_studio.publishing.pdf_builder import build_book_pdf, render_book_pdf
from puzzle_publishing_studio.publishing.preview import render_preview_pages
from puzzle_publishing_studio.publishing.qa import run_pdf_qa
from puzzle_publishing_studio.publishing.teaching_examples import verified_teaching_examples
from puzzle_publishing_studio.sudoku.inventory import load_batch_from_json, slice_batch

INVENTORY = Path(__file__).resolve().parents[1] / "output" / "sudoku_book_100.json"


def test_format_puzzle_number() -> None:
    assert format_puzzle_number(1) == "Puzzle 001"
    assert format_puzzle_number(100) == "Puzzle 100"


def test_teaching_examples_are_mathematically_correct() -> None:
    naked, hidden = verified_teaching_examples()
    assert naked.answer == 9
    assert hidden.answer == 5


def test_subtitle_reflects_quantity() -> None:
    spec = default_book_spec(puzzle_count=10)
    assert "10 " in spec.subtitle
    assert "100 " not in spec.subtitle


def test_render_from_inventory_sample(tmp_path: Path) -> None:
    inventory = load_batch_from_json(INVENTORY)
    batch = slice_batch(inventory, 10)
    spec = default_book_spec(
        puzzle_count=10,
        book_id="sample-v2",
        copyright_holder="Example Holder",
        copyright_year=2026,
    )
    pdf = tmp_path / "sample_v2.pdf"
    render_book_pdf(batch.puzzles, pdf, spec=spec)
    reader = PdfReader(str(pdf))
    assert len(reader.pages) == 19

    # Title/copyright should not print folios; page 3 should
    title_text = reader.pages[0].extract_text() or ""
    assert "10 Large-Print" in title_text.replace("\n", " ")
    # First puzzle heading
    puzzle_text = reader.pages[4].extract_text() or ""
    assert "Puzzle 001" in puzzle_text.replace("\n", " ")
    assert "Easy" in puzzle_text

    qa = run_pdf_qa(pdf, spec=spec, batch=batch)
    assert qa.pdf_digits_match, qa.issues
    assert qa.margins_ok, qa.issues
    assert qa.passed, qa.issues


def test_build_book_from_inventory_cli_path(tmp_path: Path) -> None:
    spec = default_book_spec(puzzle_count=10, book_id="inv-10")
    pdf, batch = build_book_pdf(
        tmp_path / "from_inv.pdf",
        spec=spec,
        from_inventory=INVENTORY,
    )
    assert batch.count == 10
    assert pdf.exists()
    qa = run_pdf_qa(pdf, spec=spec, batch=batch)
    assert qa.passed, qa.issues
    previews = render_preview_pages(pdf, tmp_path / "prev", pages=[1, 4, 5, 15])
    assert len(previews) == 4
