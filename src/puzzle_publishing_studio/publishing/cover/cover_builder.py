"""Generate a professional full-wrap KDP paperback cover PDF with ReportLab."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.colors import Color
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from puzzle_publishing_studio.core.exceptions import GenerationError
from puzzle_publishing_studio.publishing.cover.cover_spec import CoverSpec
from puzzle_publishing_studio.publishing.cover.dimensions import (
    SPINE_TEXT_CLEARANCE_IN,
    CoverDimensions,
    barcode_zone_pts,
    calculate_cover_dimensions,
    read_interior_page_count,
)
from puzzle_publishing_studio.publishing.fonts import (
    FONT_BOLD,
    FONT_REGULAR,
    ensure_fonts_registered,
)
from puzzle_publishing_studio.publishing.layout.grid_drawing import draw_sudoku_grid
from puzzle_publishing_studio.publishing.pdf_metadata import apply_pdf_metadata
from puzzle_publishing_studio.sudoku.generator import PuzzleResult
from puzzle_publishing_studio.sudoku.grid import is_complete_solution
from puzzle_publishing_studio.sudoku.inventory import load_batch_from_json
from puzzle_publishing_studio.sudoku.solvers.backtracking import has_unique_solution
from puzzle_publishing_studio.sudoku.solvers.logical import is_logically_solvable

# Safe inset from trim for live text (KDP recommends ≥0.125"; we keep 0.25").
TRIM_SAFE_INSET_IN = 0.25


def _rgb(rgb: tuple[float, float, float]) -> Color:
    return Color(rgb[0], rgb[1], rgb[2])


def _fit_font_size(
    text: str,
    font_name: str,
    max_width: float,
    *,
    preferred: float,
    minimum: float = 16.0,
) -> float:
    """Shrink font until measured width fits, never below *minimum*."""
    size = preferred
    while size > minimum + 1e-9:
        if stringWidth(text, font_name, size) <= max_width:
            return size
        size -= 0.5
    if stringWidth(text, font_name, minimum) > max_width:
        raise GenerationError(
            f"Text {text!r} cannot fit within {max_width:.1f} pt at minimum {minimum} pt"
        )
    return minimum


def _wrap_fit(
    text: str,
    font_name: str,
    font_size: float,
    max_width: float,
) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        if stringWidth(trial, font_name, font_size) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
            if stringWidth(current, font_name, font_size) > max_width:
                raise GenerationError(
                    f"Word {word!r} exceeds wrap width at {font_size} pt"
                )
    if current:
        lines.append(current)
    return lines


def _select_cover_puzzle(spec: CoverSpec) -> PuzzleResult:
    batch = load_batch_from_json(spec.inventory_path)
    if spec.cover_puzzle_id > batch.count:
        raise GenerationError(
            f"cover_puzzle_id {spec.cover_puzzle_id} exceeds inventory size {batch.count}"
        )
    item = batch.puzzles[spec.cover_puzzle_id - 1]
    if not item.is_valid:
        raise GenerationError("Cover puzzle failed validation flags")
    if not has_unique_solution(item.puzzle):
        raise GenerationError("Cover puzzle is not uniquely solvable")
    if not is_logically_solvable(item.puzzle):
        raise GenerationError("Cover puzzle is not beginner-solvable")
    if not is_complete_solution(item.solution):
        raise GenerationError("Cover puzzle solution is incomplete")
    return item


def _draw_front(
    canvas: Canvas,
    *,
    dims: CoverDimensions,
    spec: CoverSpec,
    puzzle: PuzzleResult,
) -> None:
    colors = spec.colors
    x0 = dims.front_left_pt
    y0 = dims.panel_bottom_pt
    w = dims.trim_width_pt
    h = dims.trim_height_pt

    # Teal fill through the exterior right/top/bottom bleed, ending at the
    # exact media-box edge (fixes the prior shortfall ~1 bleed short of width).
    canvas.setFillColor(_rgb(colors.teal))
    canvas.rect(
        x0,
        0.0,
        dims.full_width_pt - x0,
        dims.full_height_pt,
        stroke=0,
        fill=1,
    )

    safe = TRIM_SAFE_INSET_IN * 72.0
    inset = max(0.32 * 72.0, safe)
    content_width = w - 2 * inset
    top = y0 + h - inset

    # Title stack: Big & Easy / SUDOKU / for Seniors
    y = top
    line1_size = _fit_font_size(
        spec.copy.front_line1, FONT_BOLD, content_width, preferred=44, minimum=22
    )
    canvas.setFillColor(_rgb(colors.white))
    canvas.setFont(FONT_BOLD, line1_size)
    canvas.drawCentredString(x0 + w / 2.0, y - line1_size, spec.copy.front_line1)
    y -= line1_size * 1.12

    sudoku_size = _fit_font_size(
        spec.copy.front_sudoku, FONT_BOLD, content_width, preferred=78, minimum=36
    )
    canvas.setFont(FONT_BOLD, sudoku_size)
    canvas.drawCentredString(x0 + w / 2.0, y - sudoku_size, spec.copy.front_sudoku)
    y -= sudoku_size * 1.02

    line3_size = _fit_font_size(
        spec.copy.front_line3, FONT_BOLD, content_width, preferred=42, minimum=22
    )
    canvas.setFont(FONT_BOLD, line3_size)
    canvas.drawCentredString(x0 + w / 2.0, y - line3_size, spec.copy.front_line3)
    y -= line3_size * 1.2

    # Accent rule
    canvas.setStrokeColor(_rgb(colors.cream))
    canvas.setLineWidth(2.0)
    rule_w = min(180.0, content_width * 0.4)
    canvas.line(x0 + w / 2.0 - rule_w / 2.0, y, x0 + w / 2.0 + rule_w / 2.0, y)
    y -= 18

    # Subtitle — two larger centered lines (explicit split, not auto-wrap soup)
    sub_lines = [spec.copy.subtitle_line1, spec.copy.subtitle_line2]
    sub_size = 20.0
    while sub_size >= 16.0:
        if all(
            stringWidth(line, FONT_REGULAR, sub_size) <= content_width for line in sub_lines
        ):
            break
        sub_size -= 0.5
    else:
        raise GenerationError("Subtitle lines cannot fit at 16 pt")
    canvas.setFont(FONT_REGULAR, sub_size)
    for line in sub_lines:
        canvas.drawCentredString(x0 + w / 2.0, y - sub_size, line)
        y -= sub_size * 1.28
    y -= 12

    # LARGE PRINT badge — larger for thumbnail readability
    badge = spec.copy.large_print_badge
    badge_size = 20.0
    pad_x, pad_y = 18.0, 10.0
    bw = stringWidth(badge, FONT_BOLD, badge_size) + 2 * pad_x
    bh = badge_size + 2 * pad_y
    bx = x0 + (w - bw) / 2.0
    by = y - bh
    canvas.setFillColor(_rgb(colors.cream))
    canvas.roundRect(bx, by, bw, bh, 8, stroke=0, fill=1)
    canvas.setFillColor(_rgb(colors.teal))
    canvas.setFont(FONT_BOLD, badge_size)
    canvas.drawCentredString(bx + bw / 2.0, by + pad_y, badge)
    y = by - 18

    # Centered author pen name at the bottom, fully inside trim (≥0.25" inset).
    # Optional brand imprint may appear beneath the author for future books.
    author = (spec.author or "").strip()
    brand = (spec.brand or "").strip()
    author_size = 0.0
    brand_size = 0.0
    if author:
        author_size = _fit_font_size(
            author, FONT_REGULAR, content_width, preferred=18, minimum=14
        )
    if brand:
        brand_size = _fit_font_size(
            brand.upper(), FONT_BOLD, content_width, preferred=12, minimum=10
        )

    bottom_descent = (brand_size or author_size or 14.0) * 0.25
    lowest_baseline = y0 + safe + bottom_descent + 2.0
    if brand and author:
        brand_baseline = lowest_baseline
        author_baseline = brand_baseline + brand_size * 1.45
        stack_top = author_baseline + author_size
    elif author:
        author_baseline = lowest_baseline
        brand_baseline = author_baseline
        stack_top = author_baseline + author_size
    elif brand:
        brand_baseline = lowest_baseline
        author_baseline = brand_baseline
        stack_top = brand_baseline + brand_size
    else:
        author_baseline = lowest_baseline
        brand_baseline = lowest_baseline
        stack_top = lowest_baseline + 14.0
    name_reserve = stack_top - y0 + 14.0

    available = y - (y0 + name_reserve) - 8
    if available < 200:
        raise GenerationError("Front cover lacks space for the featured Sudoku grid")
    grid_size = min(content_width, available)
    grid_x = x0 + (w - grid_size) / 2.0
    grid_y = y0 + name_reserve
    pad = 14.0
    canvas.setFillColor(_rgb(colors.cream))
    canvas.roundRect(
        grid_x - pad,
        grid_y - pad,
        grid_size + 2 * pad,
        grid_size + 2 * pad,
        8,
        stroke=0,
        fill=1,
    )
    draw_sudoku_grid(
        canvas,
        puzzle=puzzle.puzzle,
        x=grid_x,
        y=grid_y,
        size=grid_size,
        digit_font_size=max(18.0, grid_size / 14.0),
        thin_line=1.0,
        thick_line=3.0,
        bold_digits=True,
    )

    canvas.setFillColor(_rgb(colors.white))
    if author:
        canvas.setFont(FONT_REGULAR, author_size)
        canvas.drawCentredString(x0 + w / 2.0, author_baseline, author)
    if brand:
        canvas.setFont(FONT_BOLD, brand_size)
        canvas.drawCentredString(x0 + w / 2.0, brand_baseline, brand.upper())


def _draw_back(
    canvas: Canvas,
    *,
    dims: CoverDimensions,
    spec: CoverSpec,
) -> None:
    colors = spec.colors
    x0 = dims.back_left_pt
    y0 = dims.panel_bottom_pt
    w = dims.trim_width_pt
    h = dims.trim_height_pt

    # Cream through left exterior bleed; stop at spine fold
    canvas.setFillColor(_rgb(colors.cream))
    canvas.rect(
        0.0,
        0.0,
        dims.spine_left_pt,
        dims.full_height_pt,
        stroke=0,
        fill=1,
    )

    safe = TRIM_SAFE_INSET_IN * 72.0
    inset = max(0.4 * 72.0, safe)
    content_left = x0 + inset
    content_width = w - 2 * inset
    _bx0, _by0, _bx1, by1 = barcode_zone_pts(dims)

    # Vertical budget from top safe area down to above the barcode zone
    top = y0 + h - inset
    content_bottom_limit = by1 + 16.0

    # Measure section heights at preferred sizes, then distribute leftover gap
    head_size = _fit_font_size(
        spec.copy.back_headline, FONT_BOLD, content_width, preferred=34, minimum=20
    )
    body = 19.0
    while body >= 18.0:
        try:
            intro_lines = _wrap_fit(spec.copy.back_intro, FONT_REGULAR, body, content_width)
            break
        except GenerationError:
            body -= 0.5
    else:
        intro_lines = _wrap_fit(spec.copy.back_intro, FONT_REGULAR, 18.0, content_width)
        body = 18.0

    benefit_size = min(19.0, body)
    benefit_blocks: list[list[str]] = []
    for benefit in spec.copy.back_benefits:
        benefit_blocks.append(
            _wrap_fit(f"•  {benefit}", FONT_REGULAR, benefit_size, content_width)
        )
    close_size = min(19.0, body)
    close_lines = _wrap_fit(spec.copy.back_closing, FONT_BOLD, close_size, content_width)

    section_gap_count = 4  # after headline, intro, benefits header+list, before close
    used = (
        head_size * 1.35
        + len(intro_lines) * body * 1.35
        + 16  # "Inside this book"
        + sum(len(block) * benefit_size * 1.35 + 6 for block in benefit_blocks)
        + len(close_lines) * close_size * 1.35
    )
    available = top - content_bottom_limit
    leftover = max(0.0, available - used)
    gap = leftover / (section_gap_count + 1)

    canvas.setFillColor(_rgb(colors.teal))
    y = top - gap

    canvas.setFont(FONT_BOLD, head_size)
    canvas.drawCentredString(x0 + w / 2.0, y - head_size, spec.copy.back_headline)
    y -= head_size * 1.35 + gap

    canvas.setFont(FONT_REGULAR, body)
    for line in intro_lines:
        canvas.drawString(content_left, y - body, line)
        y -= body * 1.35
    y -= gap

    canvas.setFont(FONT_BOLD, benefit_size)
    canvas.drawString(content_left, y - benefit_size, "Inside this book")
    y -= benefit_size * 1.5
    canvas.setFont(FONT_REGULAR, benefit_size)
    for block in benefit_blocks:
        for line in block:
            if y - benefit_size < content_bottom_limit:
                raise GenerationError("Back-cover benefits collide with barcode zone")
            canvas.drawString(content_left, y - benefit_size, line)
            y -= benefit_size * 1.35
        y -= 6
    y -= gap

    canvas.setFont(FONT_BOLD, close_size)
    for line in close_lines:
        if y - close_size < content_bottom_limit:
            break
        canvas.drawString(content_left, y - close_size, line)
        y -= close_size * 1.35

    # Optional imprint above barcode zone (never inside it)
    brand = (spec.brand or "").strip()
    if brand:
        canvas.setFont(FONT_BOLD, 14)
        canvas.drawString(content_left, by1 + 16, brand.upper())


def _draw_spine(
    canvas: Canvas,
    *,
    dims: CoverDimensions,
    spec: CoverSpec,
) -> None:
    colors = spec.colors
    x0 = dims.spine_left_pt
    y0 = dims.panel_bottom_pt
    w = dims.spine_width_pt
    h = dims.trim_height_pt

    canvas.setFillColor(_rgb(colors.teal))
    canvas.rect(
        x0,
        0.0,
        w,
        dims.full_height_pt,
        stroke=0,
        fill=1,
    )

    clearance = SPINE_TEXT_CLEARANCE_IN * 72.0
    usable = w - 2 * clearance
    if usable < 8:
        raise GenerationError("Spine too narrow for text after fold clearance")

    # Standard English / US trade: top → bottom when front faces right (−90°).
    # Title is always present; optional spine brand for future imprints.
    title = spec.copy.spine_title
    brand = (spec.copy.spine_brand or (spec.brand or "").upper()).strip()
    title_size = _fit_font_size(title, FONT_BOLD, h * 0.7, preferred=12, minimum=7)
    brand_size = 0.0
    if brand:
        brand_size = _fit_font_size(brand, FONT_BOLD, h * 0.3, preferred=9, minimum=7)
    if title_size > usable + 1e-9 or (brand and brand_size > usable + 1e-9):
        raise GenerationError("Spine typography exceeds fold clearance")

    canvas.saveState()
    cx = x0 + w / 2.0
    cy = y0 + h / 2.0
    canvas.translate(cx, cy)
    canvas.rotate(-90)
    canvas.setFillColor(_rgb(colors.white))
    canvas.setFont(FONT_BOLD, title_size)
    # Center the short title along the spine when no brand is present.
    title_x = 0.0 if not brand else h * 0.12
    canvas.drawCentredString(title_x, -title_size * 0.35, title)
    if brand:
        canvas.setFont(FONT_BOLD, brand_size)
        canvas.drawCentredString(-h * 0.28, -brand_size * 0.35, brand)
    canvas.restoreState()


def build_cover_pdf(
    path: str | Path,
    *,
    spec: CoverSpec | None = None,
    interior_pdf: str | Path | None = None,
    page_count: int | None = None,
) -> tuple[Path, CoverDimensions, PuzzleResult]:
    """Render the full-wrap cover PDF. Returns path, dimensions, cover puzzle."""
    spec = spec or CoverSpec()
    spec.validate()
    ensure_fonts_registered(spec.font_dir)

    if page_count is None:
        interior = Path(interior_pdf) if interior_pdf else Path(spec.interior_pdf)
        if not interior.exists():
            raise GenerationError(f"Interior PDF not found: {interior}")
        page_count = read_interior_page_count(str(interior))

    dims = calculate_cover_dimensions(
        page_count=page_count,
        trim_width_in=spec.trim_width_in,
        trim_height_in=spec.trim_height_in,
        paper=spec.paper,
        ink=spec.ink,
    )
    puzzle = _select_cover_puzzle(spec)

    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    canvas = Canvas(
        str(destination),
        pagesize=(dims.full_width_pt, dims.full_height_pt),
    )
    apply_pdf_metadata(
        canvas,
        title=spec.title,
        author=spec.author,
        subject=spec.subtitle,
        brand=spec.brand,
    )
    _draw_back(canvas, dims=dims, spec=spec)
    _draw_spine(canvas, dims=dims, spec=spec)
    _draw_front(canvas, dims=dims, spec=spec, puzzle=puzzle)
    canvas.save()
    return destination.resolve(), dims, puzzle
