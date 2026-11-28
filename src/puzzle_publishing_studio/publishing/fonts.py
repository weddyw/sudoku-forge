"""Atkinson Hyperlegible font registration for ReportLab."""

from __future__ import annotations

from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from puzzle_publishing_studio.core.exceptions import GenerationError
from puzzle_publishing_studio.publishing.book_spec import DEFAULT_FONT_DIR

FONT_REGULAR = "AtkinsonHyperlegible"
FONT_BOLD = "AtkinsonHyperlegible-Bold"

_REGISTERED = False


def font_paths(font_dir: Path | None = None) -> tuple[Path, Path, Path]:
    root = Path(font_dir) if font_dir is not None else DEFAULT_FONT_DIR
    regular = root / "AtkinsonHyperlegible-Regular.ttf"
    bold = root / "AtkinsonHyperlegible-Bold.ttf"
    license_path = root / "OFL-AtkinsonHyperlegible.txt"
    return regular, bold, license_path


def ensure_fonts_registered(font_dir: Path | None = None) -> None:
    """Register Atkinson Hyperlegible Regular/Bold with ReportLab (once)."""
    global _REGISTERED
    if _REGISTERED:
        return
    regular, bold, license_path = font_paths(font_dir)
    missing = [p for p in (regular, bold) if not p.exists()]
    if missing:
        raise GenerationError(
            "Atkinson Hyperlegible fonts not found: "
            + ", ".join(str(p) for p in missing)
            + ". Place official TTF files under assets/fonts/."
        )
    if not license_path.exists():
        raise GenerationError(
            f"Missing font license file: {license_path}. "
            "Retain the official OFL text with the font distribution."
        )
    pdfmetrics.registerFont(TTFont(FONT_REGULAR, str(regular)))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, str(bold)))
    pdfmetrics.registerFontFamily(
        FONT_REGULAR,
        normal=FONT_REGULAR,
        bold=FONT_BOLD,
    )
    _REGISTERED = True
