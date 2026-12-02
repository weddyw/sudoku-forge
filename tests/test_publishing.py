"""Tests for PDF generation and QA."""

from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader

from puzzle_publishing_studio.publishing.book_spec import default_book_spec
from puzzle_publishing_studio.publishing.pdf_builder import build_book_pdf, render_book_pdf
from puzzle_publishing_studio.publishing.preview import render_preview_pages
from puzzle_publishing_studio.publishing.qa import run_pdf_qa
from puzzle_publishing_studio.sudoku.batch import BatchConfig, generate_batch


def test_book_spec_page_math() -> None:
    spec = default_book_spec(puzzle_count=100)
    assert spec.expected_page_count == 154
    assert spec.page_width_pt == 612
    assert spec.page_height_pt == 792

    odd = default_book_spec(puzzle_count=9)
    assert odd.solution_pages == 5
    assert odd.expected_page_count == 4 + 9 + 5


def test_book_spec_rejects_undersized_fonts() -> None:
    from puzzle_publishing_studio.publishing.book_spec import TypographySpec

    with pytest.raises(ValueError):
        default_book_spec(typography=TypographySpec(minimum_pt=16, body_pt=14))


def test_render_sample_pdf_and_qa(tmp_path: Path) -> None:
    spec = default_book_spec(
        puzzle_count=10,
        seed=101,
        book_id="sample-10",
    )
    batch = generate_batch(
        BatchConfig(
            quantity=10,
            seed=101,
            target_clues=36,
            min_clues=30,
            max_clues=45,
            max_puzzle_attempts=200,
            fingerprint_db=tmp_path / "fp.sqlite3",
            persist_fingerprints=False,
            check_persistent_store=False,
        )
    )
    pdf = tmp_path / "sample.pdf"
    render_book_pdf(batch.puzzles, pdf, spec=spec)
    assert pdf.exists()

    reader = PdfReader(str(pdf))
    assert len(reader.pages) == spec.expected_page_count  # 4 + 10 + 5 = 19
    box = reader.pages[0].mediabox
    assert abs(float(box.width) - 612) < 0.5
    assert abs(float(box.height) - 792) < 0.5

    qa = run_pdf_qa(pdf, spec=spec, batch=batch)
    assert qa.page_size_ok
    assert qa.actual_pages == spec.expected_page_count
    assert qa.solutions_match
    assert qa.no_duplicate_puzzles
    assert qa.fonts_embedded, qa.issues
    assert qa.passed, qa.issues

    previews = render_preview_pages(pdf, tmp_path / "prev", pages=[1, 5, 15])
    assert len(previews) == 3
    assert all(p.exists() for p in previews)


def test_odd_quantity_solution_pages(tmp_path: Path) -> None:
    spec = default_book_spec(puzzle_count=3, seed=3, book_id="odd3")
    pdf, batch = build_book_pdf(
        tmp_path / "odd.pdf",
        spec=spec,
        fingerprint_db=tmp_path / "odd.sqlite3",
    )
    assert batch.count == 3
    assert len(PdfReader(str(pdf)).pages) == 4 + 3 + 2
    qa = run_pdf_qa(pdf, spec=spec, batch=batch)
    assert qa.odd_quantity_ok
    assert qa.passed, qa.issues
