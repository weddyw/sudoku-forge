"""Book manifest for final print preflight artifacts."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from puzzle_publishing_studio.publishing.book_spec import (
    LOCKED_INTERIOR_PAGE_COUNT,
    LOCKED_PUZZLE_COUNT,
    BookSpec,
)
from puzzle_publishing_studio.publishing.cover.cover_spec import CoverSpec
from puzzle_publishing_studio.publishing.cover.dimensions import CoverDimensions


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_book_manifest(
    *,
    interior_pdf: Path,
    cover_pdf: Path,
    inventory_json: Path,
    interior_qa: Path,
    cover_qa: Path,
    front_preview: Path,
    wrap_preview: Path,
    book_spec: BookSpec,
    cover_spec: CoverSpec,
    cover_dims: CoverDimensions,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    files = {
        "interior_pdf": interior_pdf,
        "cover_pdf": cover_pdf,
        "inventory_json": inventory_json,
        "interior_qa": interior_qa,
        "cover_qa": cover_qa,
        "front_preview": front_preview,
        "wrap_preview": wrap_preview,
    }
    file_entries = {}
    for key, path in files.items():
        entry: dict[str, Any] = {
            "path": str(path.as_posix()),
            "exists": path.exists(),
        }
        if path.exists():
            entry["bytes"] = path.stat().st_size
            entry["sha256"] = _sha256(path)
        file_entries[key] = entry

    manifest: dict[str, Any] = {
        "product": {
            "brand": book_spec.brand,
            "title": book_spec.title,
            "subtitle": book_spec.subtitle,
            "author": book_spec.author,
            "copyright_holder": book_spec.copyright_holder,
            "copyright_year": book_spec.copyright_year,
            "trim_in": [book_spec.trim_width_in, book_spec.trim_height_in],
            "ink": cover_spec.ink,
            "paper": cover_spec.paper,
            "finish": cover_spec.finish,
            "isbn_note": cover_spec.isbn_note,
            "selling_price": cover_spec.selling_price,
            "puzzle_count": LOCKED_PUZZLE_COUNT,
            "locked_interior_page_count": LOCKED_INTERIOR_PAGE_COUNT,
        },
        "interior": {
            "expected_pages": book_spec.expected_page_count,
            "front_matter_pages": book_spec.front_matter_pages,
            "puzzle_pages": book_spec.puzzle_pages,
            "solution_pages": book_spec.solution_pages,
            "footer_min_edge_clearance_in": book_spec.footer.min_edge_clearance_in,
            "margins_in": {
                "inside": book_spec.margins.inside_in,
                "outside": book_spec.margins.outside_in,
                "top": book_spec.margins.top_in,
                "bottom": book_spec.margins.bottom_in,
            },
        },
        "cover": cover_dims.as_dict(),
        "files": file_entries,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    if extra:
        manifest["extra"] = extra
    return manifest


def write_book_manifest(manifest: dict[str, Any], path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return destination.resolve()
