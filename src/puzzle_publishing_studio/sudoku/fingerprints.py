"""Exact and canonical puzzle fingerprints.

Canonical fingerprints collapse **digit-renaming** equivalents by remapping
digits in first-appearance order (row-major scan).

Symmetry-equivalence limitations
--------------------------------
This module does **not** detect geometric or band/stack equivalents, including:

- rotations (90/180/270)
- reflections (horizontal, vertical, diagonal)
- band (row-block) or stack (column-block) permutations
- transpose

Two puzzles that are the same layout after one of those transforms but use
different clue positions relative to absolute coordinates will receive
different fingerprints. Callers that need stronger isomorphism checks must
implement those transforms separately.
"""

from __future__ import annotations

from puzzle_publishing_studio.sudoku.grid import Grid, grid_fingerprint


def exact_fingerprint(grid: Grid) -> str:
    """Exact clue-layout fingerprint (same as ``grid_fingerprint``)."""
    return grid_fingerprint(grid)


def canonical_fingerprint(grid: Grid) -> str:
    """Fingerprint invariant under digit renaming (relabeling 1–9).

    Digits are remapped by first appearance in row-major order. Empty cells
    remain ``0``. Puzzles that differ only by a permutation of digit labels
    share the same canonical fingerprint.
    """
    mapping: dict[int, int] = {}
    next_label = 1
    chars: list[str] = []
    for row in grid:
        for cell in row:
            if cell == 0:
                chars.append("0")
                continue
            if cell not in mapping:
                mapping[cell] = next_label
                next_label += 1
            chars.append(str(mapping[cell]))
    return "".join(chars)


def fingerprints_for(grid: Grid) -> tuple[str, str]:
    """Return ``(exact, canonical)`` fingerprints for *grid*."""
    return exact_fingerprint(grid), canonical_fingerprint(grid)
