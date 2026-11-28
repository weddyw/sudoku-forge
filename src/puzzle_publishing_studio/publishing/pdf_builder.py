"""Build print-ready Sudoku interior PDFs with ReportLab."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas

from puzzle_publishing_studio.core.exceptions import GenerationError
from puzzle_publishing_studio.publishing.book_spec import BookSpec, default_book_spec
from puzzle_publishing_studio.publishing.fonts import (
    FONT_BOLD,
    FONT_REGULAR,
    ensure_fonts_registered,
)
from puzzle_publishing_studio.publishing.layout.geometry import PageGeometry, page_geometry
from puzzle_publishing_studio.publishing.layout.grid_drawing import draw_sudoku_grid
from puzzle_publishing_studio.sudoku.batch import BatchConfig, BatchResult, generate_batch
from puzzle_publishing_studio.sudoku.generator import PuzzleResult


FRONT_MATTER_FILES = (
    ("title.txt", "title"),
    ("copyright.txt", "copyright"),
    ("rules.txt", "rules"),
    ("example.txt", "example"),
)


def load_front_matter(spec: BookSpec) -> dict[str, str]:
    content: dict[str, str] = {}
    for filename, key in FRONT_MATTER_FILES:
        path = Path(spec.content_dir) / filename
        if not path.exists():
            raise GenerationError(f"Missing editable front-matter file: {path}")
        content[key] = path.read_text(encoding="utf-8").strip()
    return content


def _assert_font_size(spec: BookSpec, size: float, label: str) -> None:
    if size + 1e-9 < spec.typography.minimum_pt:
        raise GenerationError(
            f"{label} font size {size} pt is below configured minimum "
            f"{spec.typography.minimum_pt} pt; refusing to shrink silently"
        )


def _draw_wrapped_text(
    canvas: Canvas,
    text: str,
    *,
    geo: PageGeometry,
    font_name: str,
    font_size: float,
    leading: float,
    y_top: float,
) -> float:
    """Draw left-aligned wrapped paragraphs. Returns y after last line."""
    canvas.setFont(font_name, font_size)
    y = y_top
    for paragraph in text.split("\n"):
        line = paragraph.rstrip()
        if not line:
            y -= leading
            if y < geo.content_bottom:
                raise GenerationError("Front-matter text does not fit within margins")
            continue
        parts = simpleSplit(line, font_name, font_size, geo.content_width)
        for part in parts:
            if y - font_size < geo.content_bottom:
                raise GenerationError("Front-matter text does not fit within margins")
            canvas.drawString(geo.content_left, y - font_size, part)
            y -= leading
    return y


def _draw_page_number(canvas: Canvas, geo: PageGeometry, font_size: float) -> None:
    canvas.setFont(FONT_REGULAR, font_size)
    canvas.drawCentredString(
        geo.width / 2.0,
        geo.bottom / 2.0 - font_size / 2.0,
        str(geo.page_number),
    )


def _title_page(canvas: Canvas, spec: BookSpec, geo: PageGeometry, body: str) -> None:
    _assert_font_size(spec, spec.typography.title_pt, "title")
    _assert_font_size(spec, spec.typography.subtitle_pt, "subtitle")
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    title = lines[0] if lines else spec.title
    subtitle = " ".join(lines[1:]) if len(lines) > 1 else spec.subtitle

    y = geo.content_bottom + geo.content_height * 0.62
    canvas.setFont(FONT_BOLD, spec.typography.title_pt)
    for part in simpleSplit(title, FONT_BOLD, spec.typography.title_pt, geo.content_width):
        canvas.drawCentredString(geo.width / 2.0, y, part)
        y -= spec.typography.title_pt * 1.25

    y -= 18
    canvas.setFont(FONT_REGULAR, spec.typography.subtitle_pt)
    for part in simpleSplit(subtitle, FONT_REGULAR, spec.typography.subtitle_pt, geo.content_width):
        canvas.drawCentredString(geo.width / 2.0, y, part)
        y -= spec.typography.subtitle_pt * 1.3

    if spec.publisher:
        y -= 36
        canvas.setFont(FONT_REGULAR, spec.typography.minimum_pt)
        canvas.drawCentredString(geo.width / 2.0, y, spec.publisher)


def _text_page(canvas: Canvas, spec: BookSpec, geo: PageGeometry, body: str) -> None:
    _assert_font_size(spec, spec.typography.body_pt, "body")
    y_top = geo.content_bottom + geo.content_height - 4
    _draw_wrapped_text(
        canvas,
        body,
        geo=geo,
        font_name=FONT_REGULAR,
        font_size=spec.typography.body_pt,
        leading=spec.typography.body_pt * 1.35,
        y_top=y_top,
    )


def _puzzle_page(
    canvas: Canvas,
    spec: BookSpec,
    geo: PageGeometry,
    puzzle_id: int,
    item: PuzzleResult,
) -> None:
    _assert_font_size(spec, spec.typography.header_pt, "header")
    _assert_font_size(spec, spec.typography.puzzle_digit_pt, "puzzle digit")

    header = f"Puzzle {puzzle_id}"
    canvas.setFont(FONT_BOLD, spec.typography.header_pt)
    header_y = geo.content_bottom + geo.content_height - spec.typography.header_pt
    canvas.drawString(geo.content_left, header_y, header)

    grid_size = min(spec.grid_size_in * 72.0, geo.content_width)
    # Leave room for header above and writing space below
    available_height = header_y - geo.content_bottom - 28
    if grid_size > available_height:
        raise GenerationError(
            f"Puzzle grid ({grid_size:.1f} pt) does not fit vertically on page "
            f"{geo.page_number} with required margins and header"
        )

    grid_x = geo.content_left + (geo.content_width - grid_size) / 2.0
    # Position grid with writing space underneath when possible
    writing_space = 36.0
    grid_y = geo.content_bottom + writing_space
    if grid_y + grid_size > header_y - 12:
        grid_y = header_y - 12 - grid_size
        writing_space = grid_y - geo.content_bottom

    draw_sudoku_grid(
        canvas,
        puzzle=item.puzzle,
        x=grid_x,
        y=grid_y,
        size=grid_size,
        digit_font_size=spec.typography.puzzle_digit_pt,
        thin_line=spec.typography.thin_line_pt,
        thick_line=spec.typography.thick_line_pt,
    )

    if writing_space >= 24:
        canvas.setFont(FONT_REGULAR, spec.typography.minimum_pt)
        canvas.drawString(
            geo.content_left,
            geo.content_bottom + 8,
            "Notes:",
        )
        # Writing line
        canvas.setLineWidth(0.75)
        canvas.line(
            geo.content_left + 70,
            geo.content_bottom + 10,
            geo.content_left + geo.content_width,
            geo.content_bottom + 10,
        )


def _solution_page(
    canvas: Canvas,
    spec: BookSpec,
    geo: PageGeometry,
    entries: list[tuple[int, PuzzleResult]],
) -> None:
    _assert_font_size(spec, spec.typography.solution_digit_pt, "solution digit")
    _assert_font_size(spec, spec.typography.header_pt, "header")

    canvas.setFont(FONT_BOLD, spec.typography.header_pt)
    canvas.drawString(
        geo.content_left,
        geo.content_bottom + geo.content_height - spec.typography.header_pt,
        "Solutions",
    )

    # Two solutions stacked vertically
    gap = 24.0
    header_reserve = spec.typography.header_pt + 16
    usable = geo.content_height - header_reserve - gap
    grid_size = min(geo.content_width * 0.72, usable / max(len(entries), 1) - 20)
    if grid_size < 180:
        raise GenerationError(
            f"Solution grids cannot fit on page {geo.page_number} without "
            "reducing fonts below the configured minimum"
        )

    top = geo.content_bottom + geo.content_height - header_reserve
    for index, (puzzle_id, item) in enumerate(entries):
        block_top = top - index * (grid_size + gap + 18)
        canvas.setFont(FONT_BOLD, spec.typography.minimum_pt)
        canvas.drawString(geo.content_left, block_top - 14, f"Puzzle {puzzle_id}")
        grid_x = geo.content_left + (geo.content_width - grid_size) / 2.0
        grid_y = block_top - 18 - grid_size
        if grid_y < geo.content_bottom:
            raise GenerationError(
                f"Solution content overflows margins on page {geo.page_number}"
            )
        draw_sudoku_grid(
            canvas,
            puzzle=item.solution,
            x=grid_x,
            y=grid_y,
            size=grid_size,
            digit_font_size=spec.typography.solution_digit_pt,
            thin_line=spec.typography.thin_line_pt,
            thick_line=spec.typography.thick_line_pt,
        )


def render_book_pdf(
    puzzles: list[PuzzleResult],
    path: str | Path,
    *,
    spec: BookSpec | None = None,
) -> Path:
    """Render an interior PDF from already-generated puzzles."""
    spec = spec or default_book_spec(puzzle_count=len(puzzles))
    spec.puzzle_count = len(puzzles)
    spec.validate()
    if len(puzzles) != spec.puzzle_count:
        raise GenerationError("Puzzle count does not match book specification")

    ensure_fonts_registered(spec.font_dir)
    front = load_front_matter(spec)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    canvas = Canvas(
        str(destination),
        pagesize=(spec.page_width_pt, spec.page_height_pt),
    )
    # Embed fonts by using them; ReportLab embeds registered TTFs used on the canvas.
    page = 1

    # 1 Title
    geo = page_geometry(spec, page)
    _title_page(canvas, spec, geo, front["title"])
    _draw_page_number(canvas, geo, spec.typography.minimum_pt)
    canvas.showPage()
    page += 1

    # 2 Copyright
    geo = page_geometry(spec, page)
    _text_page(canvas, spec, geo, front["copyright"])
    _draw_page_number(canvas, geo, spec.typography.minimum_pt)
    canvas.showPage()
    page += 1

    # 3 Rules
    geo = page_geometry(spec, page)
    _text_page(canvas, spec, geo, front["rules"])
    _draw_page_number(canvas, geo, spec.typography.minimum_pt)
    canvas.showPage()
    page += 1

    # 4 Example
    geo = page_geometry(spec, page)
    _text_page(canvas, spec, geo, front["example"])
    _draw_page_number(canvas, geo, spec.typography.minimum_pt)
    canvas.showPage()
    page += 1

    for index, item in enumerate(puzzles, start=1):
        geo = page_geometry(spec, page)
        _puzzle_page(canvas, spec, geo, index, item)
        _draw_page_number(canvas, geo, spec.typography.minimum_pt)
        canvas.showPage()
        page += 1

    for start in range(0, len(puzzles), spec.solutions_per_page):
        chunk = [
            (i + 1, puzzles[i])
            for i in range(start, min(start + spec.solutions_per_page, len(puzzles)))
        ]
        geo = page_geometry(spec, page)
        _solution_page(canvas, spec, geo, chunk)
        _draw_page_number(canvas, geo, spec.typography.minimum_pt)
        canvas.showPage()
        page += 1

    canvas.save()

    expected = spec.expected_page_count
    # page is now last+1
    actual_pages = page - 1
    if actual_pages != expected:
        destination.unlink(missing_ok=True)
        raise GenerationError(
            f"Rendered {actual_pages} pages but expected {expected}"
        )
    return destination.resolve()


def build_book_pdf(
    path: str | Path,
    *,
    spec: BookSpec | None = None,
    fingerprint_db: str | Path | None = None,
    batch: BatchResult | None = None,
) -> tuple[Path, BatchResult]:
    """Generate puzzles (unless provided) and write the interior PDF."""
    spec = spec or default_book_spec()
    spec.validate()

    if batch is None:
        max_attempts = max(spec.puzzle_count * 25, spec.puzzle_count + 200)
        config = BatchConfig(
            quantity=spec.puzzle_count,
            seed=spec.seed,
            target_clues=spec.target_clues,
            min_clues=spec.min_clues,
            max_clues=spec.max_clues,
            max_puzzle_attempts=max_attempts,
            fingerprint_db=fingerprint_db,
            book_id=spec.book_id,
            persist_fingerprints=True,
            check_persistent_store=True,
        )
        batch = generate_batch(config)

    if batch.count != spec.puzzle_count:
        raise GenerationError(
            f"Batch produced {batch.count} puzzles; required {spec.puzzle_count}"
        )
    for item in batch.puzzles:
        if not item.is_valid:
            raise GenerationError("Refusing to publish an invalid or non-easy puzzle")

    pdf_path = render_book_pdf(batch.puzzles, path, spec=spec)
    return pdf_path, batch
