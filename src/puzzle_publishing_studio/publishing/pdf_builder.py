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
from puzzle_publishing_studio.publishing.layout.metrics import (
    puzzle_page_layout,
    solution_page_layout,
)
from puzzle_publishing_studio.publishing.pdf_metadata import apply_pdf_metadata
from puzzle_publishing_studio.publishing.teaching_examples import verified_teaching_examples
from puzzle_publishing_studio.sudoku.batch import BatchConfig, BatchResult, generate_batch
from puzzle_publishing_studio.sudoku.generator import PuzzleResult
from puzzle_publishing_studio.sudoku.inventory import load_batch_from_json, slice_batch


FRONT_MATTER_FILES = (
    ("title.txt", "title"),
    ("copyright.txt", "copyright"),
    ("rules.txt", "rules"),
    ("example.txt", "example"),
)


def _copyright_line(spec: BookSpec) -> str:
    """Build a copyright line only from provided legal fields (no invented data)."""
    if spec.copyright_year and spec.copyright_holder:
        return f"Copyright © {spec.copyright_year} {spec.copyright_holder}"
    if spec.copyright_holder:
        return f"Copyright © {spec.copyright_holder}"
    if spec.copyright_year:
        return f"Copyright © {spec.copyright_year}"
    return "Copyright notice"


def _optional_publication_block(spec: BookSpec) -> str:
    """Publisher/ISBN/author lines only when those optional fields are set."""
    lines: list[str] = []
    if spec.author:
        lines.append(f"Author: {spec.author}")
    if spec.publisher:
        lines.append(f"Publisher: {spec.publisher}")
    if spec.isbn:
        lines.append(f"ISBN: {spec.isbn}")
    if not lines:
        return ""
    return "\n" + "\n".join(lines)


def load_front_matter(spec: BookSpec) -> dict[str, str]:
    mapping = {
        "title": spec.title,
        "subtitle": spec.subtitle,
        "puzzle_count": str(spec.puzzle_count),
        "brand": spec.brand or "",
        "copyright_line": _copyright_line(spec),
        "optional_publication_block": _optional_publication_block(spec),
    }
    content: dict[str, str] = {}
    for filename, key in FRONT_MATTER_FILES:
        path = Path(spec.content_dir) / filename
        if not path.exists():
            raise GenerationError(f"Missing editable front-matter file: {path}")
        raw = path.read_text(encoding="utf-8").strip()
        try:
            formatted = raw.format(**mapping)
        except KeyError as exc:
            raise GenerationError(
                f"Unknown placeholder {exc} in front-matter file {path}"
            ) from exc
        # Collapse trailing blank lines introduced by omitted optional blocks.
        content[key] = "\n".join(
            line.rstrip() for line in formatted.strip().splitlines()
        ).strip()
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
    bold_headings: bool = True,
) -> float:
    """Draw left-aligned wrapped paragraphs. Returns y after last line."""
    y = y_top
    for paragraph in text.split("\n"):
        line = paragraph.rstrip()
        if not line:
            y -= leading * 0.7
            if y < geo.content_bottom:
                raise GenerationError("Front-matter text does not fit within margins")
            continue
        headings = {
            "Welcome to Sudoku",
            "The Rules",
            "Friendly Tips",
            "Worked Examples",
            "Naked Single",
            "Hidden Single",
        }
        is_heading = bold_headings and line in headings
        font = FONT_BOLD if is_heading else font_name
        canvas.setFont(font, font_size)
        parts = simpleSplit(line, font, font_size, geo.content_width)
        for part in parts:
            if y - font_size < geo.content_bottom:
                raise GenerationError("Front-matter text does not fit within margins")
            canvas.drawString(geo.content_left, y - font_size, part)
            y -= leading
        if is_heading:
            y -= 4
    return y


def footer_band_reportlab(
    geo: PageGeometry,
    *,
    min_edge_clearance_in: float,
) -> tuple[float, float]:
    """Return (band_bottom, band_top) in ReportLab coords for the folio region.

    Folio glyphs must stay entirely inside ``[band_bottom, band_top]``, which
    sits in the bottom margin between the KDP edge clearance and the content box.
    """
    band_bottom = min_edge_clearance_in * 72.0
    band_top = geo.content_bottom
    if band_top <= band_bottom + 8:
        raise GenerationError("Footer band is too small for page numbers")
    return band_bottom, band_top


def footer_baseline_y(
    geo: PageGeometry,
    font_size: float,
    *,
    min_edge_clearance_in: float = 0.25,
) -> float:
    """Baseline for page numbers fully inside the KDP footer band.

    Uses conservative ascent/descent estimates so rendered glyph bounds stay
    above ``min_edge_clearance_in`` from the trim and below the content box.
    """
    band_bottom, band_top = footer_band_reportlab(
        geo, min_edge_clearance_in=min_edge_clearance_in
    )
    # Conservative glyph box relative to baseline (Atkinson-like metrics).
    descent = font_size * 0.25
    ascent = font_size * 0.85
    # Required baseline so glyph bottom >= band_bottom and glyph top <= band_top.
    min_baseline = band_bottom + descent
    max_baseline = band_top - ascent
    if max_baseline < min_baseline:
        # Prefer clearing the trim edge; keep a tight fit under the content box.
        return min_baseline
    return (min_baseline + max_baseline) / 2.0


def _draw_page_number(
    canvas: Canvas,
    geo: PageGeometry,
    font_size: float,
    *,
    min_edge_clearance_in: float,
) -> None:
    canvas.setFont(FONT_REGULAR, font_size)
    canvas.drawCentredString(
        geo.content_left + geo.content_width / 2.0,
        footer_baseline_y(
            geo, font_size, min_edge_clearance_in=min_edge_clearance_in
        ),
        str(geo.page_number),
    )


def _maybe_page_number(canvas: Canvas, spec: BookSpec, geo: PageGeometry) -> None:
    if geo.page_number in spec.suppress_page_numbers_on:
        return
    _assert_font_size(spec, spec.typography.minimum_pt, "page number")
    _draw_page_number(
        canvas,
        geo,
        spec.typography.minimum_pt,
        min_edge_clearance_in=spec.footer.min_edge_clearance_in,
    )


def _title_page(canvas: Canvas, spec: BookSpec, geo: PageGeometry, body: str) -> None:
    _assert_font_size(spec, spec.typography.title_pt, "title")
    _assert_font_size(spec, spec.typography.subtitle_pt, "subtitle")
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    title = lines[0] if lines else spec.title
    subtitle = " ".join(lines[1:]) if len(lines) > 1 else spec.subtitle

    y = geo.content_bottom + geo.content_height * 0.68
    canvas.setFont(FONT_BOLD, spec.typography.title_pt)
    for part in simpleSplit(title, FONT_BOLD, spec.typography.title_pt, geo.content_width * 0.95):
        canvas.drawCentredString(geo.width / 2.0, y, part)
        y -= spec.typography.title_pt * 1.2

    # Decorative rule
    y -= 10
    canvas.setLineWidth(1.5)
    rule_half = min(120.0, geo.content_width * 0.2)
    canvas.line(geo.width / 2.0 - rule_half, y, geo.width / 2.0 + rule_half, y)
    y -= 28

    canvas.setFont(FONT_REGULAR, spec.typography.subtitle_pt)
    for part in simpleSplit(subtitle, FONT_REGULAR, spec.typography.subtitle_pt, geo.content_width):
        canvas.drawCentredString(geo.width / 2.0, y, part)
        y -= spec.typography.subtitle_pt * 1.35

    # Author pen name (required public identity). Optional brand for future books.
    if spec.author:
        y -= 36
        canvas.setFont(FONT_REGULAR, spec.typography.subtitle_pt)
        canvas.drawCentredString(geo.width / 2.0, y, spec.author)
    if spec.brand:
        y -= 28 if spec.author else 40
        canvas.setFont(FONT_REGULAR, spec.typography.minimum_pt)
        canvas.drawCentredString(geo.width / 2.0, y, spec.brand)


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


def _example_page(canvas: Canvas, spec: BookSpec, geo: PageGeometry, intro: str) -> None:
    """Worked examples with vector Sudoku illustrations."""
    _assert_font_size(spec, spec.typography.body_pt, "body")
    y = _draw_wrapped_text(
        canvas,
        intro,
        geo=geo,
        font_name=FONT_REGULAR,
        font_size=spec.typography.body_pt,
        leading=spec.typography.body_pt * 1.3,
        y_top=geo.content_bottom + geo.content_height - 4,
    )
    y -= 12
    naked, hidden = verified_teaching_examples()
    examples = (naked, hidden)
    # Two illustration blocks stacked
    block_height = (y - geo.content_bottom - 8) / 2.0
    for index, example in enumerate(examples):
        block_top = y - index * block_height
        canvas.setFont(FONT_BOLD, spec.typography.minimum_pt)
        canvas.drawString(geo.content_left, block_top - spec.typography.minimum_pt, example.title)
        text_width = geo.content_width * 0.48
        canvas.setFont(FONT_REGULAR, spec.typography.minimum_pt)
        text_y = block_top - spec.typography.minimum_pt - 10
        for part in simpleSplit(
            example.explanation, FONT_REGULAR, spec.typography.minimum_pt, text_width
        ):
            if text_y - spec.typography.minimum_pt < geo.content_bottom:
                raise GenerationError("Worked example text does not fit")
            canvas.drawString(geo.content_left, text_y - spec.typography.minimum_pt, part)
            text_y -= spec.typography.minimum_pt * 1.25

        grid_size = min(geo.content_width * 0.42, block_height - 48)
        if grid_size < 160:
            raise GenerationError("Teaching grids are too small for 16pt digits")
        grid_x = geo.content_left + geo.content_width - grid_size
        grid_y = block_top - 20 - grid_size
        if grid_y < geo.content_bottom + spec.typography.minimum_pt + 4:
            raise GenerationError("Teaching grids overflow page margins")
        _assert_font_size(spec, spec.typography.minimum_pt, "teaching digit")
        draw_sudoku_grid(
            canvas,
            puzzle=example.grid,
            x=grid_x,
            y=grid_y,
            size=grid_size,
            digit_font_size=spec.typography.minimum_pt,
            thin_line=spec.typography.thin_line_pt,
            thick_line=spec.typography.thick_line_pt,
            bold_digits=True,
            highlight=example.highlight,
        )
        canvas.setFont(FONT_REGULAR, spec.typography.minimum_pt)
        canvas.drawCentredString(
            grid_x + grid_size / 2.0,
            grid_y - spec.typography.minimum_pt - 2,
            f"Answer: {example.answer}",
        )


def _puzzle_page(
    canvas: Canvas,
    spec: BookSpec,
    geo: PageGeometry,
    puzzle_id: int,
    item: PuzzleResult,
) -> None:
    layout = puzzle_page_layout(spec, geo, puzzle_id)
    canvas.setFont(FONT_BOLD, spec.typography.puzzle_header_pt)
    canvas.drawCentredString(geo.width / 2.0, layout.header_baseline_y, layout.header_text)

    canvas.setFont(FONT_REGULAR, spec.typography.difficulty_pt)
    canvas.drawCentredString(
        geo.width / 2.0, layout.difficulty_baseline_y, layout.difficulty_text
    )

    draw_sudoku_grid(
        canvas,
        puzzle=item.puzzle,
        x=layout.grid_x,
        y=layout.grid_y,
        size=layout.grid_size,
        digit_font_size=spec.typography.puzzle_digit_pt,
        thin_line=spec.typography.thin_line_pt,
        thick_line=spec.typography.thick_line_pt,
        bold_digits=True,
    )

    canvas.setFont(FONT_REGULAR, spec.typography.minimum_pt)
    canvas.drawString(geo.content_left, layout.notes_label_y, "Notes")
    canvas.setLineWidth(0.75)
    inset = max(spec.typography.thick_line_pt, 2.0)
    for line_y in layout.notes_line_ys:
        # Inset so stroke width stays inside configured margins
        x0 = geo.content_left + inset
        x1 = geo.content_left + geo.content_width - inset
        canvas.line(x0, line_y, x1, line_y)


def _solution_page(
    canvas: Canvas,
    spec: BookSpec,
    geo: PageGeometry,
    entries: list[tuple[int, PuzzleResult]],
) -> None:
    layout = solution_page_layout(spec, geo, entries)
    canvas.setFont(FONT_BOLD, spec.typography.header_pt)
    canvas.drawCentredString(geo.width / 2.0, layout.title_baseline_y, layout.page_title)

    for block, (_pid, item) in zip(layout.blocks, entries, strict=True):
        canvas.setFont(FONT_BOLD, spec.typography.solution_label_pt)
        canvas.drawCentredString(geo.width / 2.0, block.label_baseline_y, block.label)
        draw_sudoku_grid(
            canvas,
            puzzle=item.solution,
            x=block.grid_x,
            y=block.grid_y,
            size=block.grid_size,
            digit_font_size=spec.typography.solution_digit_pt,
            thin_line=spec.typography.thin_line_pt,
            thick_line=spec.typography.thick_line_pt,
            bold_digits=True,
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
    apply_pdf_metadata(
        canvas,
        title=spec.title,
        author=spec.author,
        subject=spec.subtitle,
        brand=spec.brand,
    )
    page = 1

    geo = page_geometry(spec, page)
    _title_page(canvas, spec, geo, front["title"])
    _maybe_page_number(canvas, spec, geo)
    canvas.showPage()
    page += 1

    geo = page_geometry(spec, page)
    _text_page(canvas, spec, geo, front["copyright"])
    _maybe_page_number(canvas, spec, geo)
    canvas.showPage()
    page += 1

    geo = page_geometry(spec, page)
    _text_page(canvas, spec, geo, front["rules"])
    _maybe_page_number(canvas, spec, geo)
    canvas.showPage()
    page += 1

    geo = page_geometry(spec, page)
    _example_page(canvas, spec, geo, front["example"])
    _maybe_page_number(canvas, spec, geo)
    canvas.showPage()
    page += 1

    for index, item in enumerate(puzzles, start=1):
        geo = page_geometry(spec, page)
        _puzzle_page(canvas, spec, geo, index, item)
        _maybe_page_number(canvas, spec, geo)
        canvas.showPage()
        page += 1

    for start in range(0, len(puzzles), spec.solutions_per_page):
        chunk = [
            (i + 1, puzzles[i])
            for i in range(start, min(start + spec.solutions_per_page, len(puzzles)))
        ]
        geo = page_geometry(spec, page)
        _solution_page(canvas, spec, geo, chunk)
        _maybe_page_number(canvas, spec, geo)
        canvas.showPage()
        page += 1

    canvas.save()

    expected = spec.expected_page_count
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
    from_inventory: str | Path | None = None,
) -> tuple[Path, BatchResult]:
    """Write an interior PDF from inventory, provided batch, or fresh generation."""
    spec = spec or default_book_spec()
    spec.validate()

    if batch is None and from_inventory is not None:
        inventory = load_batch_from_json(from_inventory)
        if inventory.count < spec.puzzle_count:
            raise GenerationError(
                f"Inventory has {inventory.count} puzzles; need {spec.puzzle_count}"
            )
        batch = (
            inventory
            if inventory.count == spec.puzzle_count
            else slice_batch(inventory, spec.puzzle_count)
        )
    elif batch is None:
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
