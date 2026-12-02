"""Stress-test generation: create and independently re-validate many puzzles."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from puzzle_publishing_studio.sudoku.batch import BatchConfig, generate_batch
from puzzle_publishing_studio.sudoku.grid import clue_count, is_complete_solution
from puzzle_publishing_studio.sudoku.solvers.backtracking import (
    has_unique_solution,
    solve,
)
from puzzle_publishing_studio.sudoku.solvers.logical import logical_solve_with_stats


@dataclass
class StressTestReport:
    """Independent validation report for a large generation run."""

    quantity_requested: int
    quantity_generated: int
    seed: int
    generation_seconds: float
    validation_seconds: float
    total_seconds: float
    passed: bool
    failed_validations: list[dict[str, Any]] = field(default_factory=list)
    batch_stats: dict[str, Any] = field(default_factory=dict)
    generated_at: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "quantity_requested": self.quantity_requested,
            "quantity_generated": self.quantity_generated,
            "seed": self.seed,
            "generation_seconds": round(self.generation_seconds, 4),
            "validation_seconds": round(self.validation_seconds, 4),
            "total_seconds": round(self.total_seconds, 4),
            "passed": self.passed,
            "failed_validations": self.failed_validations,
            "batch_stats": self.batch_stats,
            "generated_at": self.generated_at,
        }


def run_stress_test(
    *,
    quantity: int = 1000,
    seed: int = 20261128,
    target_clues: int = 36,
    min_clues: int = 30,
    max_clues: int = 45,
    max_puzzle_attempts: int | None = None,
    fingerprint_db: str | Path | None = None,
    book_id: str = "stress-test",
) -> StressTestReport:
    """Generate *quantity* easy puzzles and independently re-validate each."""
    if max_puzzle_attempts is None:
        max_puzzle_attempts = max(quantity * 20, quantity + 500)

    config = BatchConfig(
        quantity=quantity,
        seed=seed,
        target_clues=target_clues,
        min_clues=min_clues,
        max_clues=max_clues,
        max_puzzle_attempts=max_puzzle_attempts,
        fingerprint_db=fingerprint_db,
        book_id=book_id,
        persist_fingerprints=True,
        check_persistent_store=True,
    )

    started = time.perf_counter()
    batch = generate_batch(config)
    generation_seconds = time.perf_counter() - started

    failures: list[dict[str, Any]] = []
    v_started = time.perf_counter()
    seen_exact: set[str] = set()
    seen_canonical: set[str] = set()

    for index, item in enumerate(batch.puzzles, start=1):
        reasons: list[str] = []
        if not item.is_valid:
            reasons.append("result_flags_invalid")
        if not (min_clues <= item.clue_count <= max_clues):
            reasons.append(f"clue_count_out_of_range:{item.clue_count}")
        if clue_count(item.puzzle) != item.clue_count:
            reasons.append("clue_count_mismatch")
        if not is_complete_solution(item.solution):
            reasons.append("solution_incomplete")
        if not has_unique_solution(item.puzzle):
            reasons.append("not_unique")
        logical = logical_solve_with_stats(item.puzzle)
        if not logical.solved:
            reasons.append("not_logically_solvable")
        elif logical.grid != item.solution:
            reasons.append("logical_solution_mismatch")
        backtracked = solve(item.puzzle)
        if backtracked is None or backtracked != item.solution:
            reasons.append("backtracking_mismatch")
        if item.exact_fingerprint in seen_exact:
            reasons.append("exact_duplicate_in_batch")
        if item.canonical_fingerprint in seen_canonical:
            reasons.append("canonical_duplicate_in_batch")
        seen_exact.add(item.exact_fingerprint)
        seen_canonical.add(item.canonical_fingerprint)
        if reasons:
            failures.append({"id": index, "reasons": reasons})

    validation_seconds = time.perf_counter() - v_started
    total_seconds = time.perf_counter() - started

    return StressTestReport(
        quantity_requested=quantity,
        quantity_generated=batch.count,
        seed=batch.seed_used,
        generation_seconds=generation_seconds,
        validation_seconds=validation_seconds,
        total_seconds=total_seconds,
        passed=len(failures) == 0 and batch.count == quantity,
        failed_validations=failures,
        batch_stats=batch.stats.as_dict(),
        generated_at=datetime.now(timezone.utc).isoformat(),
    )


def write_stress_report(report: StressTestReport, path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report.as_dict(), indent=2) + "\n", encoding="utf-8")
    return destination.resolve()
