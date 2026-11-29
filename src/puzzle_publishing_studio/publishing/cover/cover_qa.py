"""QA checks for full-wrap paperback cover PDFs."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pymupdf
from pypdf import PdfReader

from puzzle_publishing_studio.publishing.cover.cover_spec import TEAL, CoverSpec
from puzzle_publishing_studio.publishing.cover.dimensions import (
    SPINE_TEXT_CLEARANCE_IN,
    CoverDimensions,
    barcode_zone_pts,
)
from puzzle_publishing_studio.publishing.pdf_metadata import metadata_looks_public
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

# Deep teal #0F4C5C in 0–255
TEAL_RGB = (
    int(round(TEAL[0] * 255)),
    int(round(TEAL[1] * 255)),
    int(round(TEAL[2] * 255)),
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
    """Barcode zone must contain no text and no barcode-like graphics."""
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


def _front_author_inside_trim(
    page: pymupdf.Page,
    dims: CoverDimensions,
    *,
    author: str | None,
) -> tuple[bool, str]:
    """Author pen-name glyph box must stay inside the front trim (≥0.25\" inset)."""
    if not (author or "").strip():
        return True, ""
    needle = author.strip().upper()
    safe = 0.25 * 72.0
    page_h = page.rect.height
    front_x0 = dims.front_left_pt
    front_x1 = dims.front_left_pt + dims.trim_width_pt
    max_glyph_bottom = page_h - (dims.panel_bottom_pt + safe)
    min_glyph_top = page_h - (dims.panel_bottom_pt + dims.trim_height_pt - safe)
    for block in page.get_text("dict").get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = (span.get("text") or "").strip().upper()
                if needle not in text and not any(
                    part and part in text for part in needle.split()
                ):
                    continue
                x0, y0, x1, y1 = span["bbox"]
                cx = (x0 + x1) / 2.0
                if not (front_x0 - 1 <= cx <= front_x1 + 1):
                    continue
                # Prefer the lower front-panel author line
                if y1 < page_h * 0.55:
                    continue
                if y1 > max_glyph_bottom + 0.75:
                    return (
                        False,
                        f"front author glyph extends below trim safe inset "
                        f"({text!r} y1={y1:.1f} > {max_glyph_bottom:.1f})",
                    )
                if y0 < min_glyph_top - 0.75:
                    return False, f"front author glyph outside top trim safe inset ({text!r})"
                if x0 < front_x0 + safe - 1 or x1 > front_x1 - safe + 1:
                    return False, f"front author glyph outside side trim safe inset ({text!r})"
                return True, ""
    return False, f"front author {author!r} not found inside trim"


def _right_bleed_coverage(page: pymupdf.Page, dims: CoverDimensions) -> tuple[bool, dict[str, Any]]:
    """Inspect rendered edge pixels: right exterior bleed must be teal, not white."""
    # Render at 2× for stable sampling
    mat = pymupdf.Matrix(2, 2)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    scale = 2.0
    full_w = dims.full_width_pt * scale
    # Sample the outermost ~bleed width on the right, mid and corners vertically
    bleed_px = max(2, int(dims.bleed_pt * scale) - 1)
    right_edge = int(round(full_w)) - 1
    if right_edge >= pix.width:
        right_edge = pix.width - 1
    ys = [
        int(pix.height * 0.1),
        int(pix.height * 0.5),
        int(pix.height * 0.9),
    ]
    white_hits = 0
    teal_hits = 0
    samples = 0
    for x in range(right_edge - bleed_px + 1, right_edge + 1):
        if x < 0 or x >= pix.width:
            continue
        for y in ys:
            r, g, b = pix.pixel(x, y)
            samples += 1
            if r > 245 and g > 245 and b > 245:
                white_hits += 1
            # Allow modest anti-aliasing distance from exact teal
            if (
                abs(r - TEAL_RGB[0]) <= 18
                and abs(g - TEAL_RGB[1]) <= 18
                and abs(b - TEAL_RGB[2]) <= 18
            ):
                teal_hits += 1
    ok = white_hits == 0 and teal_hits >= max(1, samples // 2)
    return ok, {
        "samples": samples,
        "white_hits": white_hits,
        "teal_hits": teal_hits,
        "right_edge_px": right_edge,
        "bleed_px_sampled": bleed_px,
        "pixmap_size": [pix.width, pix.height],
    }


def _thumbnail_sudoku_readable(page: pymupdf.Page, dims: CoverDimensions) -> tuple[bool, str]:
    """Rough thumbnail check: SUDOKU remains present and high-contrast when scaled down."""
    mat = pymupdf.Matrix(0.15, 0.15)
    page_h = page.rect.height
    x0 = dims.front_left_pt
    x1 = dims.front_left_pt + dims.trim_width_pt
    y_bottom_rl = dims.panel_bottom_pt
    y_top_rl = dims.panel_bottom_pt + dims.trim_height_pt
    clip = pymupdf.Rect(x0, page_h - y_top_rl, x1, page_h - y_bottom_rl)
    pix = page.get_pixmap(matrix=mat, clip=clip, alpha=False)
    # Ensure we still have non-flat content (title/grid contrast)
    if pix.width < 40 or pix.height < 40:
        return False, "thumbnail pixmap too small"
    # Sample variance
    vals = []
    step = max(1, pix.width // 20)
    for x in range(0, pix.width, step):
        for y in range(0, pix.height, step):
            r, g, b = pix.pixel(x, y)
            vals.append((r + g + b) / 3.0)
    if not vals:
        return False, "no thumbnail samples"
    mean = sum(vals) / len(vals)
    var = sum((v - mean) ** 2 for v in vals) / len(vals)
    if var < 80:
        return False, f"thumbnail contrast too low (var={var:.1f})"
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

    meta = {k: (str(v) if v is not None else None) for k, v in (reader.metadata or {}).items()}
    issues.extend(
        metadata_looks_public(meta, expected_author=spec.author, brand=spec.brand)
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

    bleed_ok = False
    bleed_details: dict[str, Any] = {}
    author_ok = False
    thumb_ok = False

    doc = pymupdf.open(str(path))
    try:
        page = doc[0]
        text_norm = _normalize(page.get_text("text") or "")
        required = [
            "SUDOKU",
            "LARGE PRINT",
            "RELAX. SOLVE. ENJOY.",
            "BIG & EASY SUDOKU",
            "BIG & EASY",
            "FOR SENIORS",
        ]
        if spec.author:
            required.append(spec.author.upper())
        if spec.brand:
            required.append(spec.brand.upper())
        for needle in required:
            if needle not in text_norm:
                issues.append(f"missing cover text: {needle}")
        if "PONDERLANE PRESS" in text_norm and not (spec.brand or "").upper() == "PONDERLANE PRESS":
            issues.append("cover still contains removed brand 'PONDERLANE PRESS'")

        zone = barcode_zone_pts(dims)
        if not _barcode_zone_empty(page, zone):
            issues.append("KDP barcode zone is not empty")

        ok, msg = _spine_text_clearance(page, dims)
        if not ok:
            issues.append(msg)

        author_ok, author_msg = _front_author_inside_trim(
            page, dims, author=spec.author
        )
        if not author_ok:
            issues.append(author_msg)

        bleed_ok, bleed_details = _right_bleed_coverage(page, dims)
        if not bleed_ok:
            issues.append(
                f"right-edge bleed incomplete: white_hits={bleed_details.get('white_hits')} "
                f"teal_hits={bleed_details.get('teal_hits')}"
            )

        thumb_ok, thumb_msg = _thumbnail_sudoku_readable(page, dims)
        if not thumb_ok:
            issues.append(f"thumbnail readability: {thumb_msg}")
    finally:
        doc.close()

    details = {
        **dims.as_dict(),
        "brand": spec.brand,
        "author": spec.author,
        "selling_price": spec.selling_price,
        "isbn_note": spec.isbn_note,
        "finish": spec.finish,
        "cover_puzzle_id": spec.cover_puzzle_id,
        "barcode_zone_pt": list(barcode_zone_pts(dims)),
        "kdp_template_verification": KDP_TEMPLATE_VERIFICATION,
        "size_ok": size_ok,
        "right_bleed_ok": bleed_ok,
        "right_bleed_details": bleed_details,
        "front_author_inside_trim": author_ok,
        "thumbnail_ok": thumb_ok,
    }
    return CoverQAReport(
        pdf_path=str(path.resolve()),
        passed=len(issues) == 0 and size_ok and bleed_ok and author_ok and thumb_ok,
        issues=issues,
        details=details,
    )


def write_cover_qa_report(report: CoverQAReport, path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report.as_dict(), indent=2) + "\n", encoding="utf-8")
    return destination.resolve()
