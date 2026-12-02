"""Vector Sudoku grid drawing for ReportLab canvases."""

from __future__ import annotations

from reportlab.pdfgen.canvas import Canvas

from puzzle_publishing_studio.publishing.fonts import FONT_BOLD, FONT_REGULAR
from puzzle_publishing_studio.sudoku.grid import SIZE, Grid


def draw_sudoku_grid(
    canvas: Canvas,
    *,
    puzzle: Grid,
    x: float,
    y: float,
    size: float,
    digit_font_size: float,
    thin_line: float,
    thick_line: float,
    show_empties: bool = True,
    bold_digits: bool = False,
    highlight: tuple[int, int] | None = None,
) -> None:
    """Draw a square Sudoku grid with lower-left at (x, y).

    Coordinates use ReportLab's bottom-left origin.
    """
    cell = size / SIZE
    canvas.setStrokeColorRGB(0, 0, 0)
    canvas.setFillColorRGB(0, 0, 0)

    if highlight is not None:
        hr, hc = highlight
        canvas.setFillColorRGB(0.92, 0.92, 0.92)
        canvas.rect(
            x + hc * cell,
            y + (SIZE - 1 - hr) * cell,
            cell,
            cell,
            stroke=0,
            fill=1,
        )
        canvas.setFillColorRGB(0, 0, 0)

    # Thin lines
    canvas.setLineWidth(thin_line)
    for i in range(SIZE + 1):
        if i % 3 == 0:
            continue
        offset = i * cell
        canvas.line(x + offset, y, x + offset, y + size)
        canvas.line(x, y + offset, x + size, y + offset)

    # Thick 3×3 and outer borders
    canvas.setLineWidth(thick_line)
    for i in range(0, SIZE + 1, 3):
        offset = i * cell
        canvas.line(x + offset, y, x + offset, y + size)
        canvas.line(x, y + offset, x + size, y + offset)

    font = FONT_BOLD if bold_digits else FONT_REGULAR
    canvas.setFont(font, digit_font_size)
    for r in range(SIZE):
        for c in range(SIZE):
            value = puzzle[r][c]
            if value == 0:
                continue
            text = str(value)
            cx = x + c * cell + cell / 2.0
            cy = y + (SIZE - 1 - r) * cell + cell / 2.0
            canvas.drawCentredString(cx, cy - digit_font_size * 0.35, text)
