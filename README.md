# Puzzle Publishing Studio

Modular toolkit for generating professional, print-ready puzzle books for Amazon KDP.

**Phase 1:** mathematically verified Sudoku generation engine  
**Phase 2:** engine hardening + print-ready PDF interiors  
**Phase 2.1:** professional layout refinement — reuses the published puzzle inventory  
**Phase 2.2:** final publication prep (this release) — Ponderlane Press brand, copyright field omission, notes/footer QA

No GUI, cover generator, word-search engine, external API, or automated publishing yet.

## Features

### Engine
- Randomized valid 9×9 Sudoku solutions
- Easy puzzles via clue removal (unique + naked/hidden singles only)
- Configurable clue range (`min` / `target` / `max`)
- Logical solving statistics (naked singles, hidden singles, total steps)
- Exact + **canonical** fingerprints (digit-renaming equivalents)
- Persistent SQLite fingerprint store across book runs
- Stress-test command for 1,000 independently re-validated puzzles
- Never silently accepts invalid puzzles or relaxes easy-only rules

### Publishing
- ReportLab vector PDF interiors (8.5×11 in, B&W, no bleed)
- Atkinson Hyperlegible Regular/Bold embedded (OFL license retained)
- Large-print defaults: body 18 pt, puzzle digits 30 pt, minimum 16 pt
- Mirrored inside/outside margins for odd/even pages
- Editable front-matter text files
- Automated PDF QA + PNG page previews

### Canonical fingerprint limitation
Canonical fingerprints detect **digit renaming** only. They do **not** detect rotations, reflections, band/stack permutations, or transpose equivalents.

## Requirements

- Python **3.11+**
- Dependencies: `reportlab`, `pypdf`, `pymupdf`
- Fonts in `assets/fonts/` (Atkinson Hyperlegible + OFL text)

## Installation

```bash
python -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## CLI

### Generate a JSON batch

```bash
python -m puzzle_publishing_studio generate -n 10 -s 424242 \
  --target-clues 36 --min-clues 30 --max-clues 45 \
  -o output/sudoku_batch.json
```

### Stress test (1,000 puzzles)

```bash
python -m puzzle_publishing_studio stress-test -n 1000 -s 20261128 \
  -o output/stress_test_report.json
```

### Build a print-ready book PDF

Inventory distinctions:
- **Published inventory:** `output/sudoku_book_100.json` (validated puzzle dataset)
- **Draft book:** layout PDF rendered from that inventory (e.g. `sudoku_book_100_v2.pdf`)
- **Internal sample:** short layout PDF from the same inventory (e.g. `sudoku_sample_10_v2.pdf`)

```bash
# Internal 10-puzzle layout sample (reuses inventory; does not regenerate)
python -m puzzle_publishing_studio build-book -n 10 \
  --book-id sudoku-sample-10-v2 \
  --from-json output/sudoku_book_100.json \
  --pdf output/sudoku_sample_10_v2.pdf \
  --qa-report output/qa_report_sample_10_v2.json \
  --preview-dir output/previews \
  --copyright-holder "Your Name" --copyright-year 2026

# 100-puzzle draft interior (154 pages) from the same inventory
python -m puzzle_publishing_studio build-book -n 100 \
  --book-id sudoku-book-100-v2 \
  --from-json output/sudoku_book_100.json \
  --pdf output/sudoku_book_100_v2.pdf \
  --qa-report output/qa_report_v2.json \
  --preview-dir output/previews \
  --copyright-holder "Your Name" --copyright-year 2026
```

Legacy flat flags still work for generation: `python -m puzzle_publishing_studio -n 10 -s 424242`.

## Default book specification

| Setting | Value |
|--------|--------|
| Title | Big & Easy Sudoku for Seniors |
| Subtitle | 100 Large-Print Puzzles for Beginners with Easy-to-Read Solutions |
| Trim | 8.5 × 11 in (612 × 792 pt) |
| Front matter | 4 pages (editable under `content/front_matter/`) |
| Puzzles | 100 (1 per page) |
| Solutions | 2 per page |
| Total pages | 154 |
| Inside / outside margins | 0.75 in / 0.625 in (mirrored) |
| Top / bottom margins | 0.75 in |
| Grid | ~7 in square |
| Font | Atkinson Hyperlegible (embedded) |

Publisher and ISBN fields are optional and left blank unless you supply them. Front-matter files must not invent ISBNs or medical claims.

## Tests

```bash
pytest -v
```

## Project layout

```
assets/fonts/                 # Atkinson Hyperlegible + OFL license
content/front_matter/         # editable title/copyright/rules/example text
src/puzzle_publishing_studio/
  sudoku/                     # generation, solvers, fingerprints, stress test
  publishing/                 # book spec, PDF builder, QA, previews
tests/
output/                       # generated JSON/PDF/QA artifacts
```

## License

MIT for project code. Atkinson Hyperlegible fonts are under the SIL Open Font License (see `assets/fonts/OFL-AtkinsonHyperlegible.txt`).
