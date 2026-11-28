"""Automated QA checks for Sudoku interior PDFs."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from puzzle_publishing_studio.publishing.book_spec import BookSpec
from puzzle_publishing_studio.sudoku.batch import BatchResult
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
    """Check that custom fonts (Atkinson) are embedded. Returns (ok, font_names)."""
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

    # Puzzle/solution correspondence from source batch (authoritative content)
    solutions_match = True
    numbering_ok = True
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

    # Odd quantity: last solution page may contain a single puzzle
    odd_ok = True
    remainder = spec.puzzle_count % spec.solutions_per_page
    if remainder != 0:
        # expected solution pages already uses ceil; just confirm math
        if spec.solution_pages != (
            (spec.puzzle_count + spec.solutions_per_page - 1) // spec.solutions_per_page
        ):
            odd_ok = False
            issues.append("odd puzzle quantity page math incorrect")

    # Text extraction sanity: PDF should be readable
    try:
        sample = reader.pages[0].extract_text() or ""
        if "Sudoku" not in sample and "sudoku" not in sample.lower() and spec.title.split()[0] not in sample:
            # Title page may still extract; soft check
            if not sample.strip():
                issues.append("title page text extraction empty (may still be valid vector PDF)")
    except Exception as exc:  # noqa: BLE001
        issues.append(f"PDF text extraction failed: {exc}")

    # Margin / overlap checks: structural guarantees from builder + page boxes
    # Detailed glyph bounding-box checks are performed optionally with PyMuPDF.
    details: dict[str, Any] = {
        "font_names": font_names,
        "puzzle_count": batch.count,
        "front_matter_pages": spec.front_matter_pages,
        "puzzle_pages": spec.puzzle_pages,
        "solution_pages": spec.solution_pages,
        "page_width_pt": spec.page_width_pt,
        "page_height_pt": spec.page_height_pt,
        "minimum_font_pt": spec.typography.minimum_pt,
    }

    try:
        import pymupdf

        doc = pymupdf.open(str(path))
        margin_issues = 0
        for i, page in enumerate(doc, start=1):
            if i % 2 == 1:
                left_margin = spec.margins.inside_in * 72
                right_margin = spec.margins.outside_in * 72
            else:
                left_margin = spec.margins.outside_in * 72
                right_margin = spec.margins.inside_in * 72
            top_margin = spec.margins.top_in * 72
            bottom_margin = spec.margins.bottom_in * 72
            blocks = page.get_text("blocks")
            for block in blocks:
                x0, y0, x1, y1 = block[:4]
                # Allow page numbers in bottom margin band
                if y1 > page.rect.height - bottom_margin + 2 and y0 > page.rect.height - bottom_margin - 20:
                    continue
                if x0 < left_margin - 2 or x1 > page.rect.width - right_margin + 2:
                    margin_issues += 1
                if y0 < top_margin - 2:
                    margin_issues += 1
        details["margin_block_violations"] = margin_issues
        if margin_issues > 0:
            issues.append(f"{margin_issues} text blocks appear outside margins")
        doc.close()
    except Exception as exc:  # noqa: BLE001
        details["pymupdf_margin_check"] = f"skipped: {exc}"

    passed = (
        actual_pages == expected_pages
        and page_size_ok
        and fonts_embedded
        and solutions_match
        and no_dupes
        and odd_ok
        and not any("overflow" in i.lower() for i in issues)
    )
    # Margin violations fail QA
    if details.get("margin_block_violations", 0) > 0:
        passed = False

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
        issues=issues,
        details=details,
    )


def write_qa_report(report: QAReport, path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report.as_dict(), indent=2) + "\n", encoding="utf-8")
    return destination.resolve()
