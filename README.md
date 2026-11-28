# Puzzle Publishing Studio

Modular toolkit for generating professional, print-ready puzzle books for Amazon KDP.

**Phase 1 (this release):** a mathematically verified Sudoku generation engine. No GUI, PDF, cover art, or external API integration yet.

## Features

- Randomized valid 9×9 Sudoku solution grids
- Puzzle creation by controlled clue removal
- Exact-one-solution verification via backtracking
- Separate logical solver (naked singles + hidden singles) for easy difficulty
- Batch generation with seed control, quantity control, and duplicate prevention
- JSON export of puzzles, solutions, clue counts, and validation results
- Generation attempt limits and structured error handling
- Modular layout so future puzzle types can plug in beside `sudoku/`

## Requirements

- Python **3.11+**
- Optional: `pytest` for the test suite

No paid services or heavy third-party runtime dependencies.

## Installation

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Generate puzzles

```bash
# 10 easy puzzles (default), write JSON to output/sudoku_batch.json
python -m puzzle_publishing_studio --quantity 10 --seed 424242

# Or use the console script after install
pps-sudoku -n 10 -s 424242 -o output/sudoku_batch.json
```

### Useful options

| Flag | Description | Default |
|------|-------------|---------|
| `-n` / `--quantity` | Number of puzzles | `10` |
| `-s` / `--seed` | RNG seed for reproducibility | random |
| `--target-clues` | Preferred remaining clues | `36` |
| `--min-clues` | Hard floor on clues | `30` |
| `--max-attempts` | Max generation attempts for the batch | `100` |
| `-o` / `--output` | JSON output path | `output/sudoku_batch.json` |

## JSON output shape

```json
{
  "metadata": {
    "puzzle_type": "sudoku",
    "difficulty": "easy",
    "quantity_generated": 10,
    "seed": 424242,
    "generated_at": "..."
  },
  "puzzles": [
    {
      "id": 1,
      "puzzle": [[...9 rows...]],
      "solution": [[...9 rows...]],
      "clue_count": 36,
      "validation": {
        "unique_solution": true,
        "logical_solvable": true,
        "solution_matches": true,
        "accepted": true
      }
    }
  ]
}
```

## Run tests

```bash
pytest -v
```

The Phase 1 acceptance test (`tests/test_phase1_batch10.py`) generates **10** easy puzzles with seed `424242`, verifies uniqueness + logical solvability for each, checks for duplicates, and writes `output/sudoku_batch_10_easy.json`.

## Project layout

```
src/puzzle_publishing_studio/
  core/                 # shared exceptions / future shared types
  sudoku/
    grid.py             # grid helpers
    generator.py        # solution + puzzle generation
    batch.py            # seeded batch generation + dedup
    export.py           # JSON export
    solvers/
      backtracking.py   # uniqueness / full solve
      logical.py        # naked + hidden singles
  cli.py
tests/
```

## Algorithm notes

1. **Solution:** fill the three diagonal 3×3 boxes with shuffled digits, then complete the grid with randomized backtracking.
2. **Puzzle:** remove clues in shuffled order while each candidate still has exactly one solution **and** is solvable by naked/hidden singles alone.
3. **Easy only:** puzzles that require guessing or advanced techniques are rejected.

## License

MIT
