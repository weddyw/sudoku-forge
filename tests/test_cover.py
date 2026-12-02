"""Tests for KDP paperback cover generation."""

from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader

from puzzle_publishing_studio.publishing.cover.cover_builder import build_cover_pdf
from puzzle_publishing_studio.publishing.cover.cover_qa import run_cover_qa
from puzzle_publishing_studio.publishing.cover.cover_spec import CoverSpec
from puzzle_publishing_studio.publishing.cover.dimensions import (
    WHITE_PAPER_SPINE_FACTOR_IN,
    calculate_cover_dimensions,
    read_interior_page_count,
)
from puzzle_publishing_studio.sudoku.grid import SIZE

REPO = Path(__file__).resolve().parents[1]
INVENTORY = REPO / "output" / "sudoku_book_100.json"
INTERIOR = REPO / "output" / "sudoku_book_100_final.pdf"


def test_spine_and_wrap_dimensions_154() -> None:
    dims = calculate_cover_dimensions(page_count=154, trim_width_in=8.5, trim_height_in=11.0)
    assert dims.spine_factor_in == WHITE_PAPER_SPINE_FACTOR_IN
    assert dims.spine_width_in == 154 * 0.002252
    assert dims.spine_width_in == pytest.approx(0.346808)
    assert dims.full_width_in == pytest.approx(17.596808)
    assert dims.full_height_in == pytest.approx(11.25)
    # No premature rounding in intermediates
    assert dims.full_width_in == 0.125 + 8.5 + dims.spine_width_in + 8.5 + 0.125


@pytest.mark.skipif(not INTERIOR.exists(), reason="final interior PDF missing")
def test_read_interior_page_count() -> None:
    assert read_interior_page_count(str(INTERIOR)) == 154


@pytest.mark.skipif(
    not INVENTORY.exists() or not INTERIOR.exists(),
    reason="inventory or interior missing",
)
def test_build_cover_pdf_and_qa(tmp_path: Path) -> None:
    spec = CoverSpec(
        inventory_path=INVENTORY,
        interior_pdf=INTERIOR,
        cover_puzzle_id=1,
    )
    pdf, dims, puzzle = build_cover_pdf(tmp_path / "cover.pdf", spec=spec)
    assert pdf.exists()

    reader = PdfReader(str(pdf))
    assert len(reader.pages) == 1
    box = reader.pages[0].mediabox
    assert abs(float(box.width) - dims.full_width_pt) < 0.75
    assert abs(float(box.height) - dims.full_height_pt) < 0.75

    # Cover puzzle empties are genuine zeros
    empties = sum(1 for r in range(SIZE) for c in range(SIZE) if puzzle.puzzle[r][c] == 0)
    assert empties > 0

    qa = run_cover_qa(pdf, dims=dims, spec=spec, puzzle=puzzle)
    assert qa.passed, qa.issues
    assert "could not be completed" in qa.details["kdp_template_verification"]


def test_cover_rejects_missing_interior(tmp_path: Path) -> None:
    spec = CoverSpec(
        inventory_path=INVENTORY if INVENTORY.exists() else tmp_path / "missing.json",
        interior_pdf=tmp_path / "nope.pdf",
    )
    with pytest.raises(Exception):
        build_cover_pdf(tmp_path / "cover.pdf", spec=spec, page_count=None)
