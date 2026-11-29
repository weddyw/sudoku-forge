"""QA checks for full-wrap paperback cover PDFs."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pymupdf
from pypdf import PdfReader

from puzzle_publishing_studio.publishing.cover.cover_spec import CoverSpec
from puzzle_publishing_studio.publishing.cover.dimensions import (
    SPINE_TEXT_CLEARANCE_IN,
    CoverDimensions,
    barcode_zone_pts,
)
from puzzle_publishing_studio.sudoku.generator import PuzzleResult
from puzzle_publishing_studio.sudoku.solvers.backtracking import has_unique_solution
from puzzle_publishing_studio.sudoku.solvers.logical import is_logically_solvable

KDP_TEMPLATE_VERIFICATION = (
    "Official interactive KDP cover-calculator template download could not be "
    "completed in this environment (calculator page returned a system error / "
    "requires authenticated interactive download). Dimensions were verified "
    "against published KDP formulas (help topic G201953020): white paper spine = "
    "pages × 0.002252; full wrap = bleed + trim + spine + trim + bleed; "
    "bleed = 0.125 in."
)


@dataclass
class CoverQAReport:
    pdf_path: str
    passed: bool
    issues: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "pdf_path": self.pdf_path,
            "passed": self.passed,
            "issues": self.issues,
            "details": self.details,
        }


def _page_size_matches(reader: PdfReader, dims: CoverDimensions) -> bool:
    page = reader.pages[0]
    w = float(page.mediabox.width)
    h = float(page.mediabox.height)
    return abs(w - dims.full_width_pt) < 0.75 and abs(h - dims.full_height_pt) < 0.75


def _barcode_zone_empty(page: pymupdf.Page, zone: tuple[float, float, float, float]) -> bool:
    """Barcode zone must contain no text and no barcode-like graphics.

    Solid background fills (cream/white panel) are allowed so KDP can stamp
    the official barcode into an otherwise empty reserved rectangle.
    """
    x0, y0, x1, y1 = zone
    page_h = page.rect.height
    clip = pymupdf.Rect(x0, page_h - y1, x1, page_h - y0)
    text = page.get_text("text", clip=clip).strip()
    if text:
        return False
    stroke_count = 0
    for d in page.get_drawings():
        rect = d.get("rect")
        if rect is None or not rect.intersects(clip):
            continue
        if d.get("stroke") is not None and rect.width < 3 and rect.height > 20:
            stroke_count += 1
    return stroke_count < 8


def _spine_text_clearance(page: pymupdf.Page, dims: CoverDimensions) -> tuple[bool, str]:
    """Ensure spine glyphs stay inside the spine with fold clearance."""
    clearance = SPINE_TEXT_CLEARANCE_IN * 72.0
    spine_x0 = dims.spine_left_pt + clearance
    spine_x1 = dims.spine_left_pt + dims.spine_width_pt - clearance
    for block in page.get_text("dict").get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = (span.get("text") or "").strip()
                if not text:
                    continue
                x0, _y0, x1, _y1 = span["bbox"]
                cx = (x0 + x1) / 2.0
                if dims.spine_left_pt - 1 <= cx <= dims.spine_left_pt + dims.spine_width_pt + 1:
                    if x0 < spine_x0 - 0.75 or x1 > spine_x1 + 0.75:
                        return False, f"spine glyph {text!r} violates fold clearance"
    return True, ""


def _normalize(text: str) -> str:
    return " ".join(text.upper().split())


def run_cover_qa(
    pdf_path: str | Path,
    *,
    dims: CoverDimensions,
    spec: CoverSpec,
    puzzle: PuzzleResult,
) -> CoverQAReport:
    path = Path(pdf_path)
    issues: list[str] = []
    reader = PdfReader(str(path))
    if len(reader.pages) != 1:
        issues.append(f"expected 1 cover page, got {len(reader.pages)}")

    size_ok = _page_size_matches(reader, dims)
    if not size_ok:
        box = reader.pages[0].mediabox
        issues.append(
            f"cover size mismatch: got {float(box.width):.3f}×{float(box.height):.3f} pt, "
            f"expected {dims.full_width_pt:.3f}×{dims.full_height_pt:.3f} pt"
        )

    if dims.page_count == 154 and dims.trim_width_in == 8.5 and dims.trim_height_in == 11.0:
        if abs(dims.spine_width_in - 0.346808) > 1e-9:
            issues.append(f"spine width {dims.spine_width_in} != 0.346808")
        if abs(dims.full_width_in - 17.596808) > 1e-9:
            issues.append(f"full width {dims.full_width_in} != 17.596808")
        if abs(dims.full_height_in - 11.25) > 1e-9:
            issues.append(f"full height {dims.full_height_in} != 11.25")

    if not puzzle.is_valid or not has_unique_solution(puzzle.puzzle):
        issues.append("cover puzzle is not uniquely solvable")
    if not is_logically_solvable(puzzle.puzzle):
        issues.append("cover puzzle is not beginner-solvable")

    doc = pymupdf.open(str(path))
    try:
        page = doc[0]
        text_norm = _normalize(page.get_text("text") or "")
        required = [
            "SUDOKU",
            "LARGE PRINT",
            "RELAX. SOLVE. ENJOY.",
            "PONDERLANE PRESS",
            "BIG & EASY SUDOKU",
        ]
        for needle in required:
            if needle not in text_norm:
                issues.append(f"missing cover text: {needle}")

        zone = barcode_zone_pts(dims)
        if not _barcode_zone_empty(page, zone):
            issues.append("KDP barcode zone is not empty")

        ok, msg = _spine_text_clearance(page, dims)
        if not ok:
            issues.append(msg)
    finally:
        doc.close()

    details = {
        **dims.as_dict(),
        "brand": spec.brand,
        "selling_price": spec.selling_price,
        "isbn_note": spec.isbn_note,
        "finish": spec.finish,
        "cover_puzzle_id": spec.cover_puzzle_id,
        "barcode_zone_pt": list(barcode_zone_pts(dims)),
        "kdp_template_verification": KDP_TEMPLATE_VERIFICATION,
        "size_ok": size_ok,
    }
    return CoverQAReport(
        pdf_path=str(path.resolve()),
        passed=len(issues) == 0 and size_ok,
        issues=issues,
        details=details,
    )


def write_cover_qa_report(report: CoverQAReport, path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report.as_dict(), indent=2) + "\n", encoding="utf-8")
    return destination.resolve()
