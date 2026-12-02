"""Regression tests for Phase 2.2 final publication preparation."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from puzzle_publishing_studio.publishing.book_spec import default_book_spec
from puzzle_publishing_studio.publishing.layout.geometry import page_geometry
from puzzle_publishing_studio.publishing.layout.metrics import puzzle_page_layout
from puzzle_publishing_studio.publishing.pdf_builder import (
    _optional_publication_block,
    footer_baseline_y,
    load_front_matter,
    render_book_pdf,
)
from puzzle_publishing_studio.publishing.qa import run_pdf_qa
from puzzle_publishing_studio.sudoku.inventory import load_batch_from_json, slice_batch

INVENTORY = Path(__file__).resolve().parents[1] / "output" / "sudoku_book_100.json"


def test_default_brand_is_optional_and_unset() -> None:
    spec = default_book_spec(puzzle_count=10)
    assert spec.brand is None
    assert spec.author == "Ellis Ponderlane"


def test_copyright_omits_empty_publisher_and_isbn() -> None:
    spec = default_book_spec(puzzle_count=10, copyright_holder="Ada Example", copyright_year=2026)
    block = _optional_publication_block(spec)
    assert "Author: Ellis Ponderlane" in block
    assert "Publisher:" not in block
    assert "ISBN:" not in block
    text = load_front_matter(spec)["copyright"]
    assert "Not provided" not in text
    assert "Publisher:" not in text
    assert "ISBN:" not in text
    assert "Ada Example" in text
    assert "2026" in text
    assert "Author: Ellis Ponderlane" in text


def test_copyright_includes_optional_fields_when_set() -> None:
    spec = default_book_spec(
        puzzle_count=10,
        copyright_holder="Ada Example",
        copyright_year=2026,
        publisher="Ponderlane Press",
        isbn="979-8-0000-0000-0",
    )
    text = load_front_matter(spec)["copyright"]
    assert "Publisher: Ponderlane Press" in text
    assert "ISBN: 979-8-0000-0000-0" in text


def test_notes_line_spacing_about_0_3_inch() -> None:
    spec = default_book_spec(puzzle_count=10)
    geo = page_geometry(spec, 5)
    layout = puzzle_page_layout(spec, geo, 1)
    assert len(layout.notes_line_ys) >= 2
    gaps = [
        layout.notes_line_ys[i] - layout.notes_line_ys[i + 1]
        for i in range(len(layout.notes_line_ys) - 1)
    ]
    target = 0.3 * 72.0
    for gap in gaps:
        assert abs(gap - target) < 0.75


def test_footer_baseline_inside_bottom_margin() -> None:
    spec = default_book_spec(puzzle_count=10)
    geo = page_geometry(spec, 5)
    font = spec.typography.minimum_pt
    baseline = footer_baseline_y(
        geo, font, min_edge_clearance_in=spec.footer.min_edge_clearance_in
    )
    clearance = spec.footer.min_edge_clearance_in * 72.0
    descent = font * 0.25
    ascent = font * 0.85
    assert baseline - descent >= clearance - 1e-6
    assert baseline + ascent <= geo.content_bottom + 1e-6


def test_final_sample_render_and_qa(tmp_path: Path) -> None:
    inventory = load_batch_from_json(INVENTORY)
    batch = slice_batch(inventory, 10)
    spec = default_book_spec(
        puzzle_count=10,
        book_id="final-sample",
        copyright_holder="Example Holder",
        copyright_year=2026,
    )
    pdf = tmp_path / "final_sample.pdf"
    render_book_pdf(batch.puzzles, pdf, spec=spec)
    reader = PdfReader(str(pdf))
    title = reader.pages[0].extract_text() or ""
    copyright_page = reader.pages[1].extract_text() or ""
    title_flat = title.replace("\n", " ")
    assert "Ellis Ponderlane" in title_flat
    assert "Ponderlane Press" not in title_flat
    assert "Not provided" not in copyright_page
    assert "Publisher:" not in copyright_page
    assert "ISBN:" not in copyright_page
    assert "Ponderlane Press" not in copyright_page
    assert "Author: Ellis Ponderlane" in copyright_page.replace("\n", " ")

    meta = reader.metadata or {}
    assert meta.get("/Author") == "Ellis Ponderlane"
    assert meta.get("/Creator") == "Ellis Ponderlane"

    qa = run_pdf_qa(pdf, spec=spec, batch=batch)
    assert qa.margins_ok, qa.issues
    assert qa.pdf_digits_match, qa.issues
    assert qa.passed, qa.issues
