"""Render PNG previews of representative PDF pages with PyMuPDF."""

from __future__ import annotations

from pathlib import Path

import pymupdf


def render_preview_pages(
    pdf_path: str | Path,
    output_dir: str | Path,
    *,
    pages: list[int],
    prefix: str = "preview",
    zoom: float = 1.5,
) -> list[Path]:
    """Render 1-based page numbers to PNG files. Returns written paths."""
    pdf_path = Path(pdf_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open(str(pdf_path))
    written: list[Path] = []
    matrix = pymupdf.Matrix(zoom, zoom)
    try:
        for page_number in pages:
            if page_number < 1 or page_number > len(doc):
                raise ValueError(f"Page {page_number} out of range 1..{len(doc)}")
            page = doc[page_number - 1]
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            out = output_dir / f"{prefix}_page_{page_number:03d}.png"
            pix.save(str(out))
            written.append(out.resolve())
    finally:
        doc.close()
    return written
