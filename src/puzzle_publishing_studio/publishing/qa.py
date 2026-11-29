"""Automated QA checks for Sudoku interior PDFs."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pymupdf
from pypdf import PdfReader

from puzzle_publishing_studio.publishing.book_spec import BookSpec
from puzzle_publishing_studio.publishing.layout.geometry import page_geometry
from puzzle_publishing_studio.publishing.layout.metrics import puzzle_page_layout
from puzzle_publishing_studio.publishing.pdf_metadata import metadata_looks_public
from puzzle_publishing_studio.sudoku.batch import BatchResult
from puzzle_publishing_studio.sudoku.grid import SIZE, Grid, empty_grid
from puzzle_publishing_studio.sudoku.solvers.backtracking import solve
from puzzle_publishing_studio.sudoku.solvers.logical import logical_solve


@dataclass
class QAReport:
    pdf_path: str
    passed: bool
    expected_pages: int
    actual_pages: int
    page_size_ok: bool
    fonts_embedded: bool
    numbering_ok: bool
    solutions_match: bool
    no_duplicate_puzzles: bool
    odd_quantity_ok: bool
    pdf_digits_match: bool = False
    margins_ok: bool = False
    issues: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "pdf_path": self.pdf_path,
            "passed": self.passed,
            "expected_pages": self.expected_pages,
            "actual_pages": self.actual_pages,
            "page_size_ok": self.page_size_ok,
            "fonts_embedded": self.fonts_embedded,
            "numbering_ok": self.numbering_ok,
            "solutions_match": self.solutions_match,
            "no_duplicate_puzzles": self.no_duplicate_puzzles,
            "odd_quantity_ok": self.odd_quantity_ok,
            "pdf_digits_match": self.pdf_digits_match,
            "margins_ok": self.margins_ok,
            "issues": self.issues,
            "details": self.details,
        }


def _page_size_ok(reader: PdfReader, spec: BookSpec) -> bool:
    expected_w = round(spec.page_width_pt, 2)
    expected_h = round(spec.page_height_pt, 2)
    for page in reader.pages:
        box = page.mediabox
        w = round(float(box.width), 2)
        h = round(float(box.height), 2)
        if abs(w - expected_w) > 0.5 or abs(h - expected_h) > 0.5:
            return False
    return True


_STANDARD_PDF_FONTS = {
    "helvetica",
    "helvetica-bold",
    "helvetica-oblique",
    "helvetica-boldoblique",
    "times-roman",
    "times-bold",
    "times-italic",
    "times-bolditalic",
    "courier",
    "courier-bold",
    "courier-oblique",
    "courier-boldoblique",
    "symbol",
    "zapfdingbats",
}


def _fonts_embedded(reader: PdfReader) -> tuple[bool, list[str]]:
    names: set[str] = set()
    custom_ok = True
    saw_atkinson = False
    for page in reader.pages:
        resources = page.get("/Resources")
        if resources is None:
            continue
        fonts = resources.get("/Font")
        if fonts is None:
            continue
        for _font_key, font_ref in fonts.items():
            font = font_ref.get_object()
            base = str(font.get("/BaseFont", ""))
            names.add(base)
            descriptor = font.get("/FontDescriptor")
            if descriptor is None:
                descendants = font.get("/DescendantFonts")
                if descendants:
                    desc_font = descendants[0].get_object()
                    descriptor = desc_font.get("/FontDescriptor")
                    base = str(desc_font.get("/BaseFont", base))
                    names.add(base)
            bare = base.split("+")[-1].lower().lstrip("/")
            if bare in _STANDARD_PDF_FONTS:
                continue
            if "atkinson" in bare:
                saw_atkinson = True
            if descriptor is None:
                custom_ok = False
                continue
            descriptor = descriptor.get_object()
            has_file = any(
                descriptor.get(key) is not None
                for key in ("/FontFile", "/FontFile2", "/FontFile3")
            )
            if not has_file:
                custom_ok = False
    return custom_ok and saw_atkinson, sorted(names)


def _margins_for_page(spec: BookSpec, page_number: int) -> tuple[float, float, float, float]:
    if page_number % 2 == 1:
        left = spec.margins.inside_in * 72
        right = spec.margins.outside_in * 72
    else:
        left = spec.margins.outside_in * 72
        right = spec.margins.inside_in * 72
    top = spec.margins.top_in * 72
    bottom = spec.margins.bottom_in * 72
    return left, right, top, bottom


def _check_content_margins(doc: pymupdf.Document, spec: BookSpec) -> tuple[bool, int, list[str]]:
    """Verify rendered text/stroke bounds respect margins, including page numbers.

    - Body content must stay inside the content box (top/side/bottom margins).
    - Page numbers (when printed) must stay inside the explicit KDP footer band:
      between ``footer.min_edge_clearance_in`` from the trim edge and the
      content-box bottom (``margins.bottom_in``), within left/right margins.
    - Vector strokes must stay inside the content box after accounting for
      half of the configured thick stroke width.
    """
    issues: list[str] = []
    violations = 0
    half_stroke = max(spec.typography.thick_line_pt, 2.2) / 2.0
    edge_pad = 2.0
    clearance_pt = spec.footer.min_edge_clearance_in * 72.0

    for i, page in enumerate(doc, start=1):
        left, right, top, bottom = _margins_for_page(spec, i)
        page_w = page.rect.width
        page_h = page.rect.height
        content_bottom_y = page_h - bottom  # pymupdf top-origin
        # Footer band in PyMuPDF coords (top-origin):
        #   folio_band_top = content box bottom edge
        #   folio_band_bottom = page_h - clearance (glyphs must stay above this)
        folio_band_top = content_bottom_y
        folio_band_bottom = page_h - clearance_pt

        # Character-level text bounds (more accurate than block boxes).
        for block in page.get_text("dict").get("blocks", []):
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    text = (span.get("text") or "").strip()
                    if not text:
                        continue
                    bbox = span.get("bbox")
                    if not bbox:
                        continue
                    x0, y0, x1, y1 = bbox
                    size = float(span.get("size") or 0)
                    if size + 1e-9 < spec.typography.minimum_pt - 0.01:
                        violations += 1
                        issues.append(
                            f"font size {size:.1f}pt below minimum on page {i}"
                        )

                    is_folio = (
                        i not in spec.suppress_page_numbers_on
                        and text == str(i)
                        and y0 >= folio_band_top - 1
                    )
                    if is_folio:
                        if (
                            x0 < left - edge_pad
                            or x1 > page_w - right + edge_pad
                            or y0 < folio_band_top - edge_pad
                            or y1 > folio_band_bottom + edge_pad
                        ):
                            violations += 1
                            issues.append(
                                f"page number bounds outside KDP footer band on page {i} "
                                f"(bbox y={y0:.1f}..{y1:.1f}, "
                                f"band={folio_band_top:.1f}..{folio_band_bottom:.1f})"
                            )
                        continue

                    if i in spec.suppress_page_numbers_on and y0 >= folio_band_top - 1:
                        if text in {str(i), "1", "2"} and abs((x0 + x1) / 2 - page_w / 2) < 50:
                            violations += 1
                            issues.append(f"unexpected page number on suppressed page {i}")
                            continue

                    if (
                        x0 < left - edge_pad
                        or x1 > page_w - right + edge_pad
                        or y0 < top - edge_pad
                        or y1 > content_bottom_y + edge_pad
                    ):
                        violations += 1

        # Vector strokes (grids, notes lines, rules)
        for drawing in page.get_drawings():
            rect = drawing.get("rect")
            if rect is None:
                continue
            width = float(drawing.get("width") or 0)
            pad = max(half_stroke, width / 2.0) + 0.25
            if (
                rect.x0 < left - pad
                or rect.x1 > page_w - right + pad
                or rect.y0 < top - pad
                or rect.y1 > content_bottom_y + pad
            ):
                violations += 1

    # Deduplicate repetitive issue strings while keeping a count.
    if violations and not issues:
        issues.append(f"{violations} rendered bound/stroke margin violations")
    return violations == 0, violations, issues


def extract_puzzle_grid_from_page(
    page: pymupdf.Page,
    *,
    spec: BookSpec,
    page_number: int,
    puzzle_id: int,
) -> Grid:
    """Extract a 9×9 clue grid from a rendered puzzle page using layout metrics."""
    geo = page_geometry(spec, page_number)
    layout = puzzle_page_layout(spec, geo, puzzle_id)
    cell = layout.grid_size / SIZE
    # PyMuPDF uses top-left origin; ReportLab uses bottom-left.
    page_h = page.rect.height
    grid = empty_grid()

    words = page.get_text("words")  # x0,y0,x1,y1,word,...
    for w in words:
        x0, y0, x1, y1, raw = w[0], w[1], w[2], w[3], w[4]
        token = str(raw).strip()
        if token not in {"1", "2", "3", "4", "5", "6", "7", "8", "9"}:
            continue
        cx = (x0 + x1) / 2.0
        cy_top = (y0 + y1) / 2.0
        # Convert to ReportLab-ish y for comparison with layout.grid_y
        cy = page_h - cy_top
        if not (
            layout.grid_x - 1 <= cx <= layout.grid_x + layout.grid_size + 1
            and layout.grid_y - 1 <= cy <= layout.grid_y + layout.grid_size + 1
        ):
            continue
        col = int((cx - layout.grid_x) // cell)
        row_from_bottom = int((cy - layout.grid_y) // cell)
        row = SIZE - 1 - row_from_bottom
        if 0 <= row < SIZE and 0 <= col < SIZE:
            grid[row][col] = int(token)
    return grid


def _pdf_digits_match_source(
    doc: pymupdf.Document,
    spec: BookSpec,
    batch: BatchResult,
) -> tuple[bool, list[str]]:
    issues: list[str] = []
    for index, item in enumerate(batch.puzzles, start=1):
        page_number = spec.front_matter_pages + index
        page = doc[page_number - 1]
        extracted = extract_puzzle_grid_from_page(
            page, spec=spec, page_number=page_number, puzzle_id=index
        )
        if extracted != item.puzzle:
            # Count mismatches for a concise issue
            diffs = sum(
                1
                for r in range(SIZE)
                for c in range(SIZE)
                if extracted[r][c] != item.puzzle[r][c]
            )
            issues.append(f"PDF digits mismatch for puzzle {index:03d} ({diffs} cells)")
            if len(issues) >= 5:
                issues.append("… further digit mismatches omitted")
                break
    return len(issues) == 0, issues


def run_pdf_qa(
    pdf_path: str | Path,
    *,
    spec: BookSpec,
    batch: BatchResult,
) -> QAReport:
    path = Path(pdf_path)
    issues: list[str] = []
    reader = PdfReader(str(path))
    actual_pages = len(reader.pages)
    expected_pages = spec.expected_page_count

    if actual_pages != expected_pages:
        issues.append(f"page_count expected {expected_pages}, got {actual_pages}")

    page_size_ok = _page_size_ok(reader, spec)
    if not page_size_ok:
        issues.append("page dimensions are not 612×792 pt (8.5×11 in)")

    fonts_embedded, font_names = _fonts_embedded(reader)
    if not fonts_embedded:
        issues.append(f"fonts not fully embedded or Atkinson missing: {font_names}")

    solutions_match = True
    for index, item in enumerate(batch.puzzles, start=1):
        if not item.is_valid:
            solutions_match = False
            issues.append(f"puzzle {index} invalid")
            continue
        logical = logical_solve(item.puzzle)
        backtracked = solve(item.puzzle)
        if logical != item.solution or backtracked != item.solution:
            solutions_match = False
            issues.append(f"puzzle {index} solution mismatch")

    exacts = [p.exact_fingerprint for p in batch.puzzles]
    no_dupes = len(exacts) == len(set(exacts))
    if not no_dupes:
        issues.append("duplicate puzzles present in batch")

    odd_ok = True
    if spec.solution_pages != (
        (spec.puzzle_count + spec.solutions_per_page - 1) // spec.solutions_per_page
    ):
        odd_ok = False
        issues.append("odd puzzle quantity page math incorrect")

    # Title should reflect quantity
    title_text = (reader.pages[0].extract_text() or "")
    if str(spec.puzzle_count) not in title_text and spec.puzzle_count != 100:
        # For 100, subtitle still contains 100 from template
        pass
    if str(spec.puzzle_count) not in title_text:
        issues.append("title/subtitle does not reflect puzzle quantity")
    title_flat = title_text.replace("\n", " ")
    if spec.author and spec.author not in title_flat:
        issues.append(f"title page missing author pen name {spec.author!r}")
    if not spec.brand and "Ponderlane Press" in title_flat:
        issues.append("title page still contains removed brand 'Ponderlane Press'")

    meta = {k: (str(v) if v is not None else None) for k, v in (reader.metadata or {}).items()}
    issues.extend(
        metadata_looks_public(meta, expected_author=spec.author, brand=spec.brand)
    )

    details: dict[str, Any] = {
        "font_names": font_names,
        "puzzle_count": batch.count,
        "front_matter_pages": spec.front_matter_pages,
        "puzzle_pages": spec.puzzle_pages,
        "solution_pages": spec.solution_pages,
        "page_width_pt": spec.page_width_pt,
        "page_height_pt": spec.page_height_pt,
        "minimum_font_pt": spec.typography.minimum_pt,
        "puzzle_header_pt": spec.typography.puzzle_header_pt,
        "solution_digit_pt": spec.typography.solution_digit_pt,
    }

    doc = pymupdf.open(str(path))
    try:
        margins_ok, margin_violations, margin_issues = _check_content_margins(doc, spec)
        details["margin_violations"] = margin_violations
        issues.extend(margin_issues)
        if not margins_ok:
            issues.append(f"{margin_violations} margin/stroke violations detected")

        pdf_digits_ok, digit_issues = _pdf_digits_match_source(doc, spec, batch)
        issues.extend(digit_issues)

        # Numbering: puzzle pages should include Puzzle 001 style labels
        numbering_ok = True
        first_puzzle_page = doc[spec.front_matter_pages]
        label = first_puzzle_page.get_text("text") or ""
        if "Puzzle 001" not in label.replace("\n", " "):
            numbering_ok = False
            issues.append("puzzle page heading missing 'Puzzle 001' style numbering")
    finally:
        doc.close()

    passed = (
        actual_pages == expected_pages
        and page_size_ok
        and fonts_embedded
        and solutions_match
        and no_dupes
        and odd_ok
        and margins_ok
        and pdf_digits_ok
        and numbering_ok
        and not any("does not reflect puzzle quantity" in i for i in issues)
    )

    return QAReport(
        pdf_path=str(path.resolve()),
        passed=passed,
        expected_pages=expected_pages,
        actual_pages=actual_pages,
        page_size_ok=page_size_ok,
        fonts_embedded=fonts_embedded,
        numbering_ok=numbering_ok,
        solutions_match=solutions_match,
        no_duplicate_puzzles=no_dupes,
        odd_quantity_ok=odd_ok,
        pdf_digits_match=pdf_digits_ok,
        margins_ok=margins_ok,
        issues=issues,
        details=details,
    )


def write_qa_report(report: QAReport, path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report.as_dict(), indent=2) + "\n", encoding="utf-8")
    return destination.resolve()
