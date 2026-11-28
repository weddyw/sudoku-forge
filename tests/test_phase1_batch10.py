"""Phase 1 acceptance: generate and verify a batch of 10 easy Sudoku puzzles."""

from __future__ import annotations

import json
from pathlib import Path

from puzzle_publishing_studio.sudoku.batch import BatchConfig, generate_batch
from puzzle_publishing_studio.sudoku.export import export_batch_to_json
from puzzle_publishing_studio.sudoku.grid import (
    grid_fingerprint,
    is_complete_solution,
)
from puzzle_publishing_studio.sudoku.solvers.backtracking import (
    has_unique_solution,
    solve,
)
from puzzle_publishing_studio.sudoku.solvers.logical import (
    is_logically_solvable,
    logical_solve,
)

OUTPUT_DIR = Path(__file__).resolve().parents[1] / "output"
BATCH_SEED = 424242
BATCH_QUANTITY = 10


def test_generate_and_verify_ten_easy_puzzles() -> None:
    config = BatchConfig(
        quantity=BATCH_QUANTITY,
        seed=BATCH_SEED,
        target_clues=36,
        min_clues=30,
        max_clues=45,
        max_puzzle_attempts=150,
        fingerprint_db=OUTPUT_DIR / "phase1_test_fingerprints.sqlite3",
        book_id="phase1-batch10",
        persist_fingerprints=False,
        check_persistent_store=False,
    )
    batch = generate_batch(config)

    assert batch.count == BATCH_QUANTITY
    assert batch.seed_used == BATCH_SEED

    fingerprints: set[str] = set()
    for index, item in enumerate(batch.puzzles, start=1):
        assert item.is_valid, f"puzzle #{index} failed validation flags"
        assert item.clue_count >= config.min_clues
        assert is_complete_solution(item.solution)
        assert has_unique_solution(item.puzzle)
        assert is_logically_solvable(item.puzzle)

        logical = logical_solve(item.puzzle)
        assert logical is not None
        assert logical == item.solution

        backtracked = solve(item.puzzle)
        assert backtracked is not None
        assert backtracked == item.solution

        fp = grid_fingerprint(item.puzzle)
        assert fp not in fingerprints, f"duplicate puzzle at #{index}"
        fingerprints.add(fp)

    out_path = export_batch_to_json(
        batch,
        OUTPUT_DIR / "sudoku_batch_10_easy.json",
    )
    assert out_path.exists()
    payload = json.loads(out_path.read_text(encoding="utf-8"))
    assert payload["metadata"]["quantity_generated"] == BATCH_QUANTITY
    assert len(payload["puzzles"]) == BATCH_QUANTITY
    assert all(p["validation"]["accepted"] for p in payload["puzzles"])
