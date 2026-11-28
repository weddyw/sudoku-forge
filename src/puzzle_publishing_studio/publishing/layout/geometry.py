"""Page geometry with mirrored inside/outside margins."""

from __future__ import annotations

from dataclasses import dataclass

from puzzle_publishing_studio.publishing.book_spec import BookSpec


@dataclass(frozen=True)
class PageGeometry:
    page_number: int  # 1-based
    width: float
    height: float
    left: float
    right: float
    top: float
    bottom: float
    content_width: float
    content_height: float
    content_left: float
    content_bottom: float


def page_geometry(spec: BookSpec, page_number: int) -> PageGeometry:
    """Return content box for a 1-based page number with mirrored margins.

    Odd pages (recto): inside margin on the left.
    Even pages (verso): inside margin on the right.
    """
    inside = spec.margins.inside_in * 72.0
    outside = spec.margins.outside_in * 72.0
    top = spec.margins.top_in * 72.0
    bottom = spec.margins.bottom_in * 72.0
    width = spec.page_width_pt
    height = spec.page_height_pt

    if page_number % 2 == 1:
        left, right = inside, outside
    else:
        left, right = outside, inside

    content_width = width - left - right
    content_height = height - top - bottom
    if content_width <= 0 or content_height <= 0:
        raise ValueError("Margins leave no usable content area")

    return PageGeometry(
        page_number=page_number,
        width=width,
        height=height,
        left=left,
        right=right,
        top=top,
        bottom=bottom,
        content_width=content_width,
        content_height=content_height,
        content_left=left,
        content_bottom=bottom,
    )
