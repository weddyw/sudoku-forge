"""Public PDF metadata must use the author pen name."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from puzzle_publishing_studio.publishing.book_spec import default_book_spec
from puzzle_publishing_studio.publishing.cover.cover_builder import build_cover_pdf
from puzzle_publishing_studio.publishing.cover.cover_spec import CoverSpec
from puzzle_publishing_studio.publishing.pdf_builder import render_book_pdf
from puzzle_publishing_studio.publishing.pdf_metadata import (
    FORBIDDEN_PUBLIC_IDENTITY_FRAGMENTS,
    metadata_looks_public,
)
from puzzle_publishing_studio.sudoku.inventory import load_batch_from_json, slice_batch

INVENTORY = Path(__file__).resolve().parents[1] / "output" / "sudoku_book_100.json"


def test_metadata_helper_rejects_forbidden_identity() -> None:
    issues = metadata_looks_public(
        {"/Author": "William Eddy", "/Creator": "Ellis Ponderlane"},
        expected_author="Ellis Ponderlane",
        brand=None,
    )
    assert any("forbidden" in i or "expected pen name" in i for i in issues)


def test_metadata_helper_flags_removed_brand_creator() -> None:
    issues = metadata_looks_public(
        {"/Author": "Ellis Ponderlane", "/Creator": "Ponderlane Press"},
        expected_author="Ellis Ponderlane",
        brand=None,
    )
    assert any("removed brand" in i for i in issues)


def test_forbidden_fragments_include_known_legal_leakage() -> None:
    assert "william eddy" in FORBIDDEN_PUBLIC_IDENTITY_FRAGMENTS


def test_interior_and_cover_metadata_use_pen_name(tmp_path: Path) -> None:
    inventory = load_batch_from_json(INVENTORY)
    batch = slice_batch(inventory, 10)
    spec = default_book_spec(puzzle_count=10, book_id="meta-check")
    interior = tmp_path / "interior.pdf"
    render_book_pdf(batch.puzzles, interior, spec=spec)
    info = PdfReader(str(interior)).metadata or {}
    assert info.get("/Author") == "Ellis Ponderlane"
    assert info.get("/Creator") == "Ellis Ponderlane"
    assert info.get("/Title") == spec.title
    assert not metadata_looks_public(
        {k: str(v) if v is not None else None for k, v in info.items()},
        expected_author="Ellis Ponderlane",
        brand=None,
    )

    cover_spec = CoverSpec(inventory_path=INVENTORY, author="Ellis Ponderlane", brand=None)
    cover, _dims, _puzzle = build_cover_pdf(
        tmp_path / "cover.pdf", spec=cover_spec, page_count=154
    )
    cover_info = PdfReader(str(cover)).metadata or {}
    assert cover_info.get("/Author") == "Ellis Ponderlane"
    assert cover_info.get("/Creator") == "Ellis Ponderlane"
    cover_text = (PdfReader(str(cover)).pages[0].extract_text() or "")
    assert "Ponderlane Press" not in cover_text
    assert "Ellis Ponderlane" in cover_text
