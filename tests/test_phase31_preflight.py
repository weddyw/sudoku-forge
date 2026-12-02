"""Phase 3.1 print preflight and cover refinement regressions."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest
from pypdf import PdfReader

from puzzle_publishing_studio.publishing.book_spec import (
    LOCKED_INTERIOR_PAGE_COUNT,
    default_book_spec,
)
from puzzle_publishing_studio.publishing.cover.cover_builder import build_cover_pdf
from puzzle_publishing_studio.publishing.cover.cover_qa import (
    _right_bleed_coverage,
    run_cover_qa,
)
from puzzle_publishing_studio.publishing.cover.cover_spec import CoverSpec
from puzzle_publishing_studio.publishing.cover.dimensions import calculate_cover_dimensions
from puzzle_publishing_studio.publishing.pdf_builder import footer_baseline_y, render_book_pdf
from puzzle_publishing_studio.publishing.qa import run_pdf_qa
from puzzle_publishing_studio.sudoku.inventory import load_batch_from_json, slice_batch

REPO = Path(__file__).resolve().parents[1]
INVENTORY = REPO / "output" / "sudoku_book_100.json"


def test_locked_page_count_for_100_puzzle_book() -> None:
    spec = default_book_spec(puzzle_count=100)
    assert spec.expected_page_count == LOCKED_INTERIOR_PAGE_COUNT == 154


def test_default_author_pen_name_is_ellis_ponderlane() -> None:
    from puzzle_publishing_studio.publishing.book_spec import DEFAULT_AUTHOR_PEN_NAME
    from puzzle_publishing_studio.publishing.pdf_builder import (
        _copyright_line,
        _optional_publication_block,
    )

    spec = default_book_spec(puzzle_count=10)
    assert spec.author == DEFAULT_AUTHOR_PEN_NAME == "Ellis Ponderlane"
    assert spec.copyright_holder is None
    assert "Copyright notice" in _copyright_line(spec)
    assert "Author: Ellis Ponderlane" in _optional_publication_block(spec)
    assert spec.copyright_holder is None


def test_author_pen_name_is_configurable() -> None:
    spec = default_book_spec(puzzle_count=10, author="Future Pen Name")
    assert spec.author == "Future Pen Name"
    blank = default_book_spec(puzzle_count=10, author=None)
    assert blank.author is None


def test_footer_glyph_estimate_inside_kdp_band() -> None:
    spec = default_book_spec(puzzle_count=10)
    from puzzle_publishing_studio.publishing.layout.geometry import page_geometry

    geo = page_geometry(spec, 5)
    font = 16.0
    baseline = footer_baseline_y(
        geo, font, min_edge_clearance_in=spec.footer.min_edge_clearance_in
    )
    clearance = spec.footer.min_edge_clearance_in * 72.0
    assert baseline - font * 0.25 >= clearance - 1e-9
    assert baseline + font * 0.85 <= geo.content_bottom + 1e-9


@pytest.mark.skipif(not INVENTORY.exists(), reason="inventory missing")
def test_interior_page_number_bounds_in_footer_band(tmp_path: Path) -> None:
    inventory = load_batch_from_json(INVENTORY)
    batch = slice_batch(inventory, 10)
    spec = default_book_spec(puzzle_count=10, book_id="preflight-footer")
    pdf = tmp_path / "footer.pdf"
    render_book_pdf(batch.puzzles, pdf, spec=spec)

    doc = pymupdf.open(str(pdf))
    try:
        page = doc[4]  # page 5
        page_h = page.rect.height
        clearance = spec.footer.min_edge_clearance_in * 72.0
        content_bottom_y = page_h - spec.margins.bottom_in * 72.0
        folio_bottom_limit = page_h - clearance
        found = False
        for block in page.get_text("dict").get("blocks", []):
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    if (span.get("text") or "").strip() != "5":
                        continue
                    x0, y0, x1, y1 = span["bbox"]
                    # Folio lives in the bottom margin band — ignore grid digits.
                    if y0 < content_bottom_y - 1.0:
                        continue
                    if abs((x0 + x1) / 2 - page.rect.width / 2) > 80:
                        continue
                    found = True
                    assert y0 >= content_bottom_y - 1.0
                    assert y1 <= folio_bottom_limit + 1.0, (
                        f"folio y1={y1} exceeds limit {folio_bottom_limit}"
                    )
        assert found, "page 5 folio not found"
    finally:
        doc.close()

    qa = run_pdf_qa(pdf, spec=spec, batch=batch)
    assert qa.margins_ok, qa.issues
    assert qa.passed, qa.issues


@pytest.mark.skipif(not INVENTORY.exists(), reason="inventory missing")
def test_cover_right_bleed_pixel_regression(tmp_path: Path) -> None:
    interior = REPO / "output" / "sudoku_book_100_final.pdf"
    page_count = 154
    if interior.exists():
        from puzzle_publishing_studio.publishing.cover.dimensions import (
            read_interior_page_count,
        )

        page_count = read_interior_page_count(str(interior))

    spec = CoverSpec(inventory_path=INVENTORY, cover_puzzle_id=1)
    pdf, dims, puzzle = build_cover_pdf(
        tmp_path / "cover_bleed.pdf",
        spec=spec,
        page_count=page_count,
    )
    assert dims.page_count == 154
    assert abs(dims.full_width_in - 17.596808) < 1e-9

    reader = PdfReader(str(pdf))
    box = reader.pages[0].mediabox
    assert abs(float(box.width) - dims.full_width_pt) < 0.75

    doc = pymupdf.open(str(pdf))
    try:
        ok, details = _right_bleed_coverage(doc[0], dims)
        assert ok, details
        assert details["white_hits"] == 0
    finally:
        doc.close()

    qa = run_cover_qa(pdf, dims=dims, spec=spec, puzzle=puzzle)
    assert qa.details["right_bleed_ok"] is True
    assert qa.passed, qa.issues


def test_cover_dimensions_locked_154() -> None:
    dims = calculate_cover_dimensions(page_count=LOCKED_INTERIOR_PAGE_COUNT)
    assert dims.spine_width_in == pytest.approx(0.346808)
    assert dims.full_width_in == pytest.approx(17.596808)
    assert dims.full_height_in == pytest.approx(11.25)
