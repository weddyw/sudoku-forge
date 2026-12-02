"""KDP paperback full-wrap cover dimension calculations.

Formulas match Amazon KDP help topic G201953020 (black ink / white paper):

- spine_in = page_count × 0.002252
- cover_width_in = bleed + trim_width + spine + trim_width + bleed
- cover_height_in = bleed + trim_height + bleed

Bleed is 0.125 in on exterior edges.
"""

from __future__ import annotations

from dataclasses import dataclass

from pypdf import PdfReader

WHITE_PAPER_SPINE_FACTOR_IN = 0.002252
DEFAULT_BLEED_IN = 0.125
SPINE_TEXT_CLEARANCE_IN = 0.0625  # min space between spine text and fold
BARCODE_WIDTH_IN = 2.0
BARCODE_HEIGHT_IN = 1.2
BARCODE_INSET_FROM_TRIM_IN = 0.25  # keep away from trim/bleed edges


@dataclass(frozen=True)
class CoverDimensions:
    page_count: int
    trim_width_in: float
    trim_height_in: float
    bleed_in: float
    spine_factor_in: float
    paper: str
    ink: str

    @property
    def spine_width_in(self) -> float:
        return self.page_count * self.spine_factor_in

    @property
    def full_width_in(self) -> float:
        return (
            self.bleed_in
            + self.trim_width_in
            + self.spine_width_in
            + self.trim_width_in
            + self.bleed_in
        )

    @property
    def full_height_in(self) -> float:
        return self.bleed_in + self.trim_height_in + self.bleed_in

    @property
    def full_width_pt(self) -> float:
        return self.full_width_in * 72.0

    @property
    def full_height_pt(self) -> float:
        return self.full_height_in * 72.0

    @property
    def spine_width_pt(self) -> float:
        return self.spine_width_in * 72.0

    @property
    def trim_width_pt(self) -> float:
        return self.trim_width_in * 72.0

    @property
    def trim_height_pt(self) -> float:
        return self.trim_height_in * 72.0

    @property
    def bleed_pt(self) -> float:
        return self.bleed_in * 72.0

    # Panel origins in ReportLab coords (origin bottom-left of full wrap)
    @property
    def back_left_pt(self) -> float:
        return self.bleed_pt

    @property
    def spine_left_pt(self) -> float:
        return self.bleed_pt + self.trim_width_pt

    @property
    def front_left_pt(self) -> float:
        return self.spine_left_pt + self.spine_width_pt

    @property
    def panel_bottom_pt(self) -> float:
        return self.bleed_pt

    def as_dict(self) -> dict[str, float | int | str]:
        return {
            "page_count": self.page_count,
            "trim_width_in": self.trim_width_in,
            "trim_height_in": self.trim_height_in,
            "bleed_in": self.bleed_in,
            "spine_factor_in": self.spine_factor_in,
            "spine_width_in": self.spine_width_in,
            "full_width_in": self.full_width_in,
            "full_height_in": self.full_height_in,
            "paper": self.paper,
            "ink": self.ink,
            "expected_spine_154": 154 * WHITE_PAPER_SPINE_FACTOR_IN,
            "expected_full_width_154": (
                DEFAULT_BLEED_IN
                + 8.5
                + 154 * WHITE_PAPER_SPINE_FACTOR_IN
                + 8.5
                + DEFAULT_BLEED_IN
            ),
            "expected_full_height": DEFAULT_BLEED_IN + 11.0 + DEFAULT_BLEED_IN,
        }


def read_interior_page_count(pdf_path: str) -> int:
    reader = PdfReader(pdf_path)
    count = len(reader.pages)
    if count < 1:
        raise ValueError(f"Interior PDF has no pages: {pdf_path}")
    return count


def calculate_cover_dimensions(
    *,
    page_count: int,
    trim_width_in: float = 8.5,
    trim_height_in: float = 11.0,
    bleed_in: float = DEFAULT_BLEED_IN,
    spine_factor_in: float = WHITE_PAPER_SPINE_FACTOR_IN,
    paper: str = "white",
    ink: str = "black",
) -> CoverDimensions:
    if page_count < 24:
        raise ValueError("KDP paperback minimum page count is 24")
    return CoverDimensions(
        page_count=page_count,
        trim_width_in=trim_width_in,
        trim_height_in=trim_height_in,
        bleed_in=bleed_in,
        spine_factor_in=spine_factor_in,
        paper=paper,
        ink=ink,
    )


def barcode_zone_pts(dims: CoverDimensions) -> tuple[float, float, float, float]:
    """Return (x0, y0, x1, y1) for the reserved KDP barcode area on the back cover.

    LTR paperback: barcode lives near the lower-right of the back cover panel,
    inset from the trim edge. The zone is left completely empty (no fake ISBN).
    """
    inset = BARCODE_INSET_FROM_TRIM_IN * 72.0
    width = BARCODE_WIDTH_IN * 72.0
    height = BARCODE_HEIGHT_IN * 72.0
    # Back cover trim rectangle
    back_right = dims.spine_left_pt
    back_left = dims.back_left_pt
    bottom = dims.panel_bottom_pt
    x1 = back_right - inset
    x0 = x1 - width
    y0 = bottom + inset
    y1 = y0 + height
    if x0 < back_left + inset:
        x0 = back_left + inset
        x1 = x0 + width
    return x0, y0, x1, y1
