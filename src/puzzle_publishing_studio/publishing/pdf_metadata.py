"""Public-facing PDF document metadata helpers.

Metadata must use the configurable author pen name. An optional publishing
brand may be used as Creator when provided; otherwise Creator matches Author.
Never embed a legal name or anonymous placeholder in Author/Creator fields.
"""

from __future__ import annotations

from reportlab.pdfgen.canvas import Canvas

# Substrings that must never appear in public PDF info dictionaries.
# Keep this list focused on known accidental-leakage identities — not product copy.
FORBIDDEN_PUBLIC_IDENTITY_FRAGMENTS = (
    "william eddy",
    "weddy",
)

# Tooling fallback only when neither pen name nor brand is set.
DEFAULT_CREATOR_TOOL = "Puzzle Publishing Studio"


def apply_pdf_metadata(
    canvas: Canvas,
    *,
    title: str,
    author: str | None,
    subject: str,
    brand: str | None = None,
) -> None:
    """Write Title/Author/Subject/Creator using the pen name when provided."""
    pen = (author or "").strip()
    imprint = (brand or "").strip()
    canvas.setTitle(title)
    canvas.setSubject(subject)
    if pen:
        canvas.setAuthor(pen)
        canvas.setCreator(imprint or pen)
    elif imprint:
        canvas.setAuthor(imprint)
        canvas.setCreator(imprint)
    else:
        canvas.setAuthor(DEFAULT_CREATOR_TOOL)
        canvas.setCreator(DEFAULT_CREATOR_TOOL)
    _assert_no_forbidden_identity(title, pen, subject, imprint)


def _assert_no_forbidden_identity(*values: str) -> None:
    blob = " ".join(v.lower() for v in values if v)
    for fragment in FORBIDDEN_PUBLIC_IDENTITY_FRAGMENTS:
        if fragment in blob:
            raise ValueError(
                f"Refusing to embed forbidden public identity fragment {fragment!r} "
                "in PDF metadata"
            )


def metadata_looks_public(
    info: dict[str, str | None],
    *,
    expected_author: str | None,
    brand: str | None = None,
) -> list[str]:
    """Return QA issues if PDF info dict leaks a non-public identity."""
    issues: list[str] = []
    author = (info.get("/Author") or info.get("Author") or "") or ""
    creator = (info.get("/Creator") or info.get("Creator") or "") or ""
    title = (info.get("/Title") or info.get("Title") or "") or ""
    subject = (info.get("/Subject") or info.get("Subject") or "") or ""

    expected = (expected_author or "").strip()
    imprint = (brand or "").strip()
    if expected and author != expected:
        issues.append(f"PDF Author metadata is {author!r}, expected pen name {expected!r}")
    if expected and author.lower() in {"anonymous", "untitled", ""}:
        issues.append("PDF Author metadata must not be anonymous/empty when pen name is set")

    blob = f"{author} {creator} {title} {subject}".lower()
    for fragment in FORBIDDEN_PUBLIC_IDENTITY_FRAGMENTS:
        if fragment in blob:
            issues.append(f"PDF metadata contains forbidden identity fragment {fragment!r}")

    allowed_creators = {c for c in (expected, imprint, DEFAULT_CREATOR_TOOL) if c}
    if creator and allowed_creators and creator not in allowed_creators:
        if "william" in creator.lower() or creator.lower() == "anonymous":
            issues.append(f"PDF Creator metadata looks non-public: {creator!r}")
        elif "ponderlane press" in creator.lower():
            issues.append(f"PDF Creator still references removed brand: {creator!r}")
    return issues
