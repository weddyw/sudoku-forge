"""Published puzzle inventory vs draft/sample render inputs.

Distinctions:
- **Published inventory** — durable JSON dataset of validated puzzles
  (default ``output/sudoku_book_100.json``). Layout revisions reuse this file
  and must not regenerate puzzles.
- **Draft book** — a PDF rendered from the inventory for review
  (e.g. ``sudoku_book_100_v2.pdf``).
- **Internal sample** — a short PDF sliced from the same inventory for layout
  checks only (e.g. ``sudoku_sample_10_v2.pdf``), not for publication.
"""

from __future__ import annotations

import json
from pathlib import Path

from puzzle_publishing_studio.core.exceptions import GenerationError
from puzzle_publishing_studio.sudoku.batch import BatchConfig, BatchResult, BatchStats
from puzzle_publishing_studio.sudoku.generator import PuzzleResult
from puzzle_publishing_studio.sudoku.solvers.logical import LogicalStats


def load_batch_from_json(path: str | Path) -> BatchResult:
    """Load a previously exported batch JSON into a ``BatchResult``."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    meta = payload.get("metadata", {})
    puzzles_raw = payload.get("puzzles", [])
    if not puzzles_raw:
        raise GenerationError(f"No puzzles found in inventory file: {path}")

    puzzles: list[PuzzleResult] = []
    for item in puzzles_raw:
        stats_raw = item.get("logical_stats", {})
        validation = item.get("validation", {})
        puzzles.append(
            PuzzleResult(
                puzzle=item["puzzle"],
                solution=item["solution"],
                clue_count=int(item["clue_count"]),
                unique_solution=bool(validation.get("unique_solution", True)),
                logical_solvable=bool(validation.get("logical_solvable", True)),
                solution_matches=bool(validation.get("solution_matches", True)),
                logical_stats=LogicalStats(
                    naked_singles=int(stats_raw.get("naked_singles", 0)),
                    hidden_singles=int(stats_raw.get("hidden_singles", 0)),
                    total_steps=int(stats_raw.get("total_steps", 0)),
                    solved=bool(stats_raw.get("solved", True)),
                ),
                exact_fingerprint=str(item.get("exact_fingerprint", "")),
                canonical_fingerprint=str(item.get("canonical_fingerprint", "")),
            )
        )

    config = BatchConfig(
        quantity=int(meta.get("quantity_generated", len(puzzles))),
        seed=meta.get("seed"),
        target_clues=int(meta.get("target_clues", 36)),
        min_clues=int(meta.get("min_clues", 30)),
        max_clues=int(meta.get("max_clues", 45)),
        book_id=meta.get("book_id"),
        persist_fingerprints=False,
        check_persistent_store=False,
    )
    stats_raw = meta.get("stats", {})
    stats = BatchStats(
        generation_seconds=float(stats_raw.get("generation_seconds", 0)),
        attempts=int(stats_raw.get("attempts", 0)),
        failed_attempts=int(stats_raw.get("failed_attempts", 0)),
        duplicate_rejections=int(stats_raw.get("duplicate_rejections", 0)),
        persistent_duplicate_rejections=int(
            stats_raw.get("persistent_duplicate_rejections", 0)
        ),
        accepted=int(stats_raw.get("accepted", len(puzzles))),
        clue_distribution={
            str(k): int(v) for k, v in (stats_raw.get("clue_distribution") or {}).items()
        },
        validation_passed=int(stats_raw.get("validation_passed", len(puzzles))),
        validation_failed=int(stats_raw.get("validation_failed", 0)),
    )
    return BatchResult(
        config=config,
        puzzles=puzzles,
        seed_used=int(meta.get("seed") or 0),
        generated_at=str(meta.get("generated_at", "")),
        attempts=int(meta.get("generation_attempts", stats.attempts)),
        stats=stats,
    )


def slice_batch(batch: BatchResult, count: int) -> BatchResult:
    """Return a shallow-copied batch containing the first *count* puzzles."""
    if count < 1 or count > batch.count:
        raise GenerationError(
            f"Cannot slice inventory to {count} puzzles (have {batch.count})"
        )
    return BatchResult(
        config=BatchConfig(
            quantity=count,
            seed=batch.seed_used,
            target_clues=batch.config.target_clues,
            min_clues=batch.config.min_clues,
            max_clues=batch.config.max_clues,
            book_id=batch.config.book_id,
            persist_fingerprints=False,
            check_persistent_store=False,
        ),
        puzzles=list(batch.puzzles[:count]),
        seed_used=batch.seed_used,
        generated_at=batch.generated_at,
        attempts=batch.attempts,
        stats=batch.stats,
    )
