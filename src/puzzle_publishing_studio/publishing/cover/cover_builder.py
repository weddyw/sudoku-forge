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
from puzzle_publishing_studio.sudoku.generator import PuzzleResult
from puzzle_publishing_studio.sudoku.grid import is_complete_solution
from puzzle_publishing_studio.sudoku.inventory import load_batch_from_json
from puzzle_publishing_studio.sudoku.solvers.backtracking import has_unique_solution
from puzzle_publishing_studio.sudoku.solvers.logical import is_logically_solvable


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

    # Bleed extends beyond trim on outside/top/bottom
    canvas.setFillColor(_rgb(colors.teal))
    canvas.rect(
        x0 - dims.bleed_pt,
        y0 - dims.bleed_pt,
        w + dims.bleed_pt,
        h + 2 * dims.bleed_pt,
        stroke=0,
        fill=1,
    )

    inset = 0.35 * 72.0
    content_width = w - 2 * inset
    top = y0 + h - inset

    # Title stack: Big & Easy / SUDOKU / for Seniors
    y = top
    line1_size = _fit_font_size(
        spec.copy.front_line1, FONT_BOLD, content_width, preferred=36, minimum=18
    )
    canvas.setFillColor(_rgb(colors.white))
    canvas.setFont(FONT_BOLD, line1_size)
    canvas.drawCentredString(x0 + w / 2.0, y - line1_size, spec.copy.front_line1)
    y -= line1_size * 1.15

    sudoku_size = _fit_font_size(
        spec.copy.front_sudoku, FONT_BOLD, content_width, preferred=72, minimum=28
    )
    canvas.setFont(FONT_BOLD, sudoku_size)
    canvas.drawCentredString(x0 + w / 2.0, y - sudoku_size, spec.copy.front_sudoku)
    y -= sudoku_size * 1.05

    line3_size = _fit_font_size(
        spec.copy.front_line3, FONT_BOLD, content_width, preferred=34, minimum=18
    )
    canvas.setFont(FONT_BOLD, line3_size)
    canvas.drawCentredString(x0 + w / 2.0, y - line3_size, spec.copy.front_line3)
    y -= line3_size * 1.25

    # Accent rule
    canvas.setStrokeColor(_rgb(colors.cream))
    canvas.setLineWidth(2.0)
    rule_w = min(160.0, content_width * 0.35)
    canvas.line(x0 + w / 2.0 - rule_w / 2.0, y, x0 + w / 2.0 + rule_w / 2.0, y)
    y -= 22

    # Subtitle — fit with measured widths, keep highly readable
    sub_size = 18.0
    while sub_size >= 16.0:
        try:
            lines = _wrap_fit(spec.copy.subtitle, FONT_REGULAR, sub_size, content_width)
            break
        except GenerationError:
            sub_size -= 0.5
    else:
        lines = _wrap_fit(spec.copy.subtitle, FONT_REGULAR, 16.0, content_width)
        sub_size = 16.0
    canvas.setFont(FONT_REGULAR, sub_size)
    for line in lines:
        canvas.drawCentredString(x0 + w / 2.0, y - sub_size, line)
        y -= sub_size * 1.3
    y -= 14

    # LARGE PRINT badge
    badge = spec.copy.large_print_badge
    badge_size = 16.0
    pad_x, pad_y = 14.0, 8.0
    bw = stringWidth(badge, FONT_BOLD, badge_size) + 2 * pad_x
    bh = badge_size + 2 * pad_y
    bx = x0 + (w - bw) / 2.0
    by = y - bh
    canvas.setFillColor(_rgb(colors.cream))
    canvas.roundRect(bx, by, bw, bh, 6, stroke=0, fill=1)
    canvas.setFillColor(_rgb(colors.teal))
    canvas.setFont(FONT_BOLD, badge_size)
    canvas.drawCentredString(bx + bw / 2.0, by + pad_y, badge)
    y = by - 22

    # Sudoku grid on cream panel
    brand_reserve = 40.0
    available = y - (y0 + inset + brand_reserve) - 8
    if available < 220:
        raise GenerationError("Front cover lacks space for the featured Sudoku grid")
    grid_size = min(content_width, available)
    grid_x = x0 + (w - grid_size) / 2.0
    grid_y = y0 + inset + brand_reserve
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

    # Brand centered at bottom
    canvas.setFillColor(_rgb(colors.white))
    brand = spec.brand.upper()
    brand_size = _fit_font_size(brand, FONT_BOLD, content_width, preferred=16, minimum=14)
    canvas.setFont(FONT_BOLD, brand_size)
    canvas.drawCentredString(x0 + w / 2.0, y0 + inset * 0.4, brand)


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

    # Cream fill including exterior left/top/bottom bleed (not into spine)
    canvas.setFillColor(_rgb(colors.cream))
    canvas.rect(
        0,
        y0 - dims.bleed_pt,
        dims.bleed_pt + w,
        h + 2 * dims.bleed_pt,
        stroke=0,
        fill=1,
    )

    inset = 0.4 * 72.0
    content_left = x0 + inset
    content_width = w - 2 * inset
    _bx0, _by0, _bx1, by1 = barcode_zone_pts(dims)

    # Headline
    y = y0 + h - inset
    canvas.setFillColor(_rgb(colors.teal))
    head_size = _fit_font_size(
        spec.copy.back_headline, FONT_BOLD, content_width, preferred=32, minimum=18
    )
    canvas.setFont(FONT_BOLD, head_size)
    canvas.drawCentredString(x0 + w / 2.0, y - head_size, spec.copy.back_headline)
    y -= head_size * 1.4

    # Intro
    body = 16.0
    canvas.setFont(FONT_REGULAR, body)
    for line in _wrap_fit(spec.copy.back_intro, FONT_REGULAR, body, content_width):
        canvas.drawString(content_left, y - body, line)
        y -= body * 1.35
    y -= 16

    # Benefits
    canvas.setFont(FONT_BOLD, 16)
    canvas.drawString(content_left, y - 16, "Inside this book")
    y -= 28
    canvas.setFont(FONT_REGULAR, 16)
    for benefit in spec.copy.back_benefits:
        bullet = f"•  {benefit}"
        for line in _wrap_fit(bullet, FONT_REGULAR, 16, content_width):
            if y - 16 < by1 + 28:
                raise GenerationError("Back-cover benefits collide with barcode zone")
            canvas.drawString(content_left, y - 16, line)
            y -= 16 * 1.35
        y -= 4
    y -= 12

    # Closing
    close_size = 16.0
    canvas.setFont(FONT_BOLD, close_size)
    for line in _wrap_fit(spec.copy.back_closing, FONT_BOLD, close_size, content_width):
        if y - close_size < by1 + 48:
            break
        canvas.drawString(content_left, y - close_size, line)
        y -= close_size * 1.35

    # Brand wordmark above barcode zone
    canvas.setFont(FONT_BOLD, 14)
    canvas.drawString(content_left, by1 + 14, spec.brand.upper())

    # Reserved barcode area — leave completely empty (no fake barcode/ISBN)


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
        y0 - dims.bleed_pt,
        w,
        h + 2 * dims.bleed_pt,
        stroke=0,
        fill=1,
    )

    clearance = SPINE_TEXT_CLEARANCE_IN * 72.0
    usable = w - 2 * clearance
    if usable < 8:
        raise GenerationError("Spine too narrow for text after fold clearance")

    # Standard English / US trade paperback: spine text reads top → bottom
    # when the front cover faces right (rotate −90°).
    title = spec.copy.spine_title
    brand = spec.copy.spine_brand
    title_size = _fit_font_size(title, FONT_BOLD, h * 0.55, preferred=11, minimum=7)
    brand_size = _fit_font_size(brand, FONT_BOLD, h * 0.3, preferred=9, minimum=7)
    if title_size > usable + 1e-9 or brand_size > usable + 1e-9:
        raise GenerationError("Spine typography exceeds fold clearance")

    canvas.saveState()
    cx = x0 + w / 2.0
    cy = y0 + h / 2.0
    canvas.translate(cx, cy)
    canvas.rotate(-90)
    canvas.setFillColor(_rgb(colors.white))
    canvas.setFont(FONT_BOLD, title_size)
    # After −90°: +x points toward the head (top of trim)
    canvas.drawCentredString(h * 0.12, -title_size * 0.35, title)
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
    _draw_back(canvas, dims=dims, spec=spec)
    _draw_spine(canvas, dims=dims, spec=spec)
    _draw_front(canvas, dims=dims, spec=spec, puzzle=puzzle)
    canvas.save()
    return destination.resolve(), dims, puzzle
