# Puzzle Publishing Studio

Modular toolkit for generating professional, print-ready puzzle books for Amazon KDP.

**Phase 1:** mathematically verified Sudoku generation engine  
**Phase 2:** engine hardening + print-ready PDF interiors  
**Phase 2.1:** professional layout refinement — reuses the published puzzle inventory  
**Phase 2.2:** final publication prep — copyright field omission, notes/footer QA  

**Phase 3:** automated paperback cover generation  
**Phase 3.1:** final print preflight and cover refinement (this release)

No GUI, word-search engine, external API, or automated publishing. Interior page count for the 100-puzzle book is **locked at 154**.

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

### Publishing — interiors
- ReportLab vector PDF interiors (8.5×11 in, B&W, no bleed)
- Atkinson Hyperlegible Regular/Bold embedded (OFL license retained)
- Large-print defaults: body 18 pt, puzzle digits 30 pt, minimum 16 pt
- Mirrored inside/outside margins for odd/even pages
- Editable front-matter text files
- Automated PDF QA + PNG page previews

### Publishing — covers (Phase 3 / 3.1)
- ReportLab vector full-wrap paperback cover PDF
- Dimensions calculated from the actual interior page count (locked 154 for the final book)
- White-paper spine: `pages × 0.002252` in; exterior bleed 0.125 in (edge-pixel bleed regression tests)
- Configurable title, subtitle, optional brand, colors, copy, trim, and cover puzzle
- Calm Clarity front (deep teal `#0F4C5C`, cream `#FFF6E8`), cream back, teal spine
- Mathematically verified 9×9 grid from the published inventory
- Empty reserved KDP barcode zone (no fake barcode/ISBN)
- Explicit KDP footer band for interior page numbers (≥0.25 in from trim)
- Cover QA with size, text, spine-clearance, barcode-zone, bleed, and thumbnail checks
- Configurable author pen name (default **Ellis Ponderlane**); optional `copyright_holder` never invented when unset
- Public PDF metadata Author/Creator use the pen name (optional brand as Creator when set) — never a legal name
- `output/book_manifest.json` for final artifact hashes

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
- **Final interior:** `output/sudoku_book_100_final.pdf` (154 pages)
- **Internal sample:** short layout PDF from the same inventory

```bash
# Final 100-puzzle interior from the published inventory
python -m puzzle_publishing_studio build-book -n 100 \
  --book-id sudoku-book-100-final \
  --from-json output/sudoku_book_100.json \
  --pdf output/sudoku_book_100_final.pdf \
  --qa-report output/qa_report_final.json \
  --preview-dir output/previews \
  --author "Ellis Ponderlane"
```

### Build a full-wrap paperback cover

```bash
python -m puzzle_publishing_studio build-cover \
  --interior-pdf output/sudoku_book_100_final.pdf \
  --inventory output/sudoku_book_100.json \
  --pdf output/sudoku_book_cover_final.pdf \
  --qa-report output/cover_qa_report_final.json
```

Page count is read from the interior PDF (154 locked for the final book). Cover width/height follow KDP white-paper formulas.

Legacy flat flags still work for generation: `python -m puzzle_publishing_studio -n 10 -s 424242`.

## Default product specification

| Setting | Value |
|--------|--------|
| Author | Ellis Ponderlane (pen name, configurable) |
| Brand | Optional / unset for this book |
| Title | Big & Easy Sudoku for Seniors |
| Subtitle | 100 Large-Print Puzzles for Beginners with Easy-to-Read Solutions |
| Trim | 8.5 × 11 in |
| Format | Paperback, black ink, white paper, matte cover |
| Interior pages | 154 |
| Spine (154 pp) | 0.346808 in |
| Full-wrap cover | 17.596808 × 11.25 in (includes 0.125 in bleed) |
| ISBN | Free KDP ISBN (barcode zone left empty) |
| Target price | $11.99 |
| Front matter | 4 pages (editable under `content/front_matter/`) |
| Font | Atkinson Hyperlegible (embedded) |

Publisher and ISBN fields on the interior are optional and left blank unless you supply them. Front-matter files must not invent ISBNs or medical claims.

### KDP cover template verification

The official interactive KDP cover-calculator template could not be downloaded in this environment (calculator system error / authenticated interactive download). Dimensions are verified against published KDP formulas (help topic G201953020).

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
    cover/                    # full-wrap cover dimensions, builder, QA
tests/
output/                       # generated JSON/PDF/QA artifacts
```

## License

MIT for project code. Atkinson Hyperlegible fonts are under the SIL Open Font License (see `assets/fonts/OFL-AtkinsonHyperlegible.txt`).
