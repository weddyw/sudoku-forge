"""JSON export for Sudoku puzzle batches."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from puzzle_publishing_studio.sudoku.batch import BatchResult


def batch_to_dict(batch: BatchResult) -> dict[str, Any]:
    """Serialize a batch into a JSON-ready dictionary."""
    return {
        "metadata": {
            "puzzle_type": "sudoku",
            "difficulty": "easy",
            "quantity_requested": batch.config.quantity,
            "quantity_generated": batch.count,
            "seed": batch.seed_used,
            "target_clues": batch.config.target_clues,
            "min_clues": batch.config.min_clues,
            "max_clues": batch.config.max_clues,
            "generation_attempts": batch.attempts,
            "generated_at": batch.generated_at,
            "book_id": batch.config.book_id,
            "stats": batch.stats.as_dict(),
        },
        "puzzles": [
            {
                "id": index,
                "puzzle": item.puzzle,
                "solution": item.solution,
                "clue_count": item.clue_count,
                "exact_fingerprint": item.exact_fingerprint,
                "canonical_fingerprint": item.canonical_fingerprint,
                "logical_stats": item.logical_stats.as_dict(),
                "validation": {
                    "unique_solution": item.unique_solution,
                    "logical_solvable": item.logical_solvable,
                    "solution_matches": item.solution_matches,
                    "accepted": item.is_valid,
                },
            }
            for index, item in enumerate(batch.puzzles, start=1)
        ],
    }


def export_batch_to_json(
    batch: BatchResult,
    path: str | Path,
    *,
    indent: int = 2,
) -> Path:
    """Write a batch to a JSON file. Returns the resolved path."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = batch_to_dict(batch)
    destination.write_text(
        json.dumps(payload, indent=indent) + "\n",
        encoding="utf-8",
    )
    return destination.resolve()
