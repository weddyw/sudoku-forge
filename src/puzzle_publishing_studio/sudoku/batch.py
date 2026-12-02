"""Batch generation of easy Sudoku puzzles with deduplication."""

from __future__ import annotations

import random
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from puzzle_publishing_studio.core.exceptions import (
    GenerationError,
    GenerationLimitExceeded,
)
from puzzle_publishing_studio.sudoku.generator import PuzzleResult, generate_puzzle
from puzzle_publishing_studio.sudoku.store import FingerprintStore


@dataclass
class BatchConfig:
    """Configuration for a puzzle generation batch."""

    quantity: int = 10
    seed: int | None = None
    target_clues: int = 36
    min_clues: int = 30
    max_clues: int = 45
    max_puzzle_attempts: int = 100
    max_removal_attempts: int = 200
    fingerprint_db: str | Path | None = None
    book_id: str | None = None
    persist_fingerprints: bool = True
    check_persistent_store: bool = True

    def __post_init__(self) -> None:
        if self.quantity < 1:
            raise ValueError("quantity must be >= 1")
        if self.max_puzzle_attempts < 1:
            raise ValueError("max_puzzle_attempts must be >= 1")
        if not (self.min_clues <= self.target_clues <= self.max_clues):
            raise ValueError("Require min_clues <= target_clues <= max_clues")


@dataclass
class BatchStats:
    """Aggregate generation metrics for a batch run."""

    generation_seconds: float = 0.0
    attempts: int = 0
    failed_attempts: int = 0
    duplicate_rejections: int = 0
    persistent_duplicate_rejections: int = 0
    accepted: int = 0
    clue_distribution: dict[str, int] = field(default_factory=dict)
    validation_passed: int = 0
    validation_failed: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "generation_seconds": round(self.generation_seconds, 4),
            "attempts": self.attempts,
            "failed_attempts": self.failed_attempts,
            "duplicate_rejections": self.duplicate_rejections,
            "persistent_duplicate_rejections": self.persistent_duplicate_rejections,
            "accepted": self.accepted,
            "clue_distribution": dict(sorted(self.clue_distribution.items(), key=lambda kv: int(kv[0]))),
            "validation_passed": self.validation_passed,
            "validation_failed": self.validation_failed,
        }


@dataclass
class BatchResult:
    """Outcome of a batch generation run."""

    config: BatchConfig
    puzzles: list[PuzzleResult] = field(default_factory=list)
    seed_used: int = 0
    generated_at: str = ""
    attempts: int = 0
    stats: BatchStats = field(default_factory=BatchStats)

    @property
    def count(self) -> int:
        return len(self.puzzles)


def generate_batch(config: BatchConfig | None = None) -> BatchResult:
    """Generate a batch of unique easy Sudoku puzzles.

    Exact duplicates (in-batch and persistent store) and digit-renaming
    equivalents (canonical fingerprint) are rejected. Invalid or non-easy
    puzzles are never accepted to pad quantity — generation fails instead.

    Raises:
        GenerationLimitExceeded: if *quantity* cannot be reached within
            ``max_puzzle_attempts`` total generation attempts.
    """
    config = config or BatchConfig()
    seed = config.seed if config.seed is not None else random.SystemRandom().randint(0, 2**31 - 1)
    rng = random.Random(seed)

    batch = BatchResult(
        config=config,
        seed_used=seed,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
    seen_exact: set[str] = set()
    seen_canonical: set[str] = set()
    clue_counter: Counter[int] = Counter()
    store: FingerprintStore | None = None
    if config.check_persistent_store or config.persist_fingerprints:
        store = FingerprintStore(config.fingerprint_db)

    started = time.perf_counter()
    try:
        while batch.count < config.quantity:
            batch.stats.attempts += 1
            if batch.stats.attempts > config.max_puzzle_attempts:
                raise GenerationLimitExceeded(
                    f"Could only generate {batch.count}/{config.quantity} unique "
                    f"easy puzzles after {batch.stats.attempts - 1} attempts "
                    f"(limit={config.max_puzzle_attempts}). "
                    "Refusing to relax uniqueness or easy-only requirements."
                )
            try:
                result = generate_puzzle(
                    rng,
                    target_clues=config.target_clues,
                    min_clues=config.min_clues,
                    max_clues=config.max_clues,
                    max_removal_attempts=config.max_removal_attempts,
                )
            except GenerationError:
                batch.stats.failed_attempts += 1
                continue

            if not result.is_valid:
                batch.stats.failed_attempts += 1
                batch.stats.validation_failed += 1
                continue

            exact = result.exact_fingerprint
            canonical = result.canonical_fingerprint
            if exact in seen_exact or canonical in seen_canonical:
                batch.stats.duplicate_rejections += 1
                continue

            if store is not None and config.check_persistent_store:
                if store.is_duplicate(exact, canonical):
                    batch.stats.duplicate_rejections += 1
                    batch.stats.persistent_duplicate_rejections += 1
                    continue

            seen_exact.add(exact)
            seen_canonical.add(canonical)
            if store is not None and config.persist_fingerprints:
                store.add(
                    exact=exact,
                    canonical=canonical,
                    clue_count=result.clue_count,
                    book_id=config.book_id,
                )

            batch.stats.validation_passed += 1
            batch.stats.accepted += 1
            clue_counter[result.clue_count] += 1
            batch.puzzles.append(result)
    finally:
        if store is not None:
            store.close()

    batch.attempts = batch.stats.attempts
    batch.stats.generation_seconds = time.perf_counter() - started
    batch.stats.clue_distribution = {str(k): v for k, v in clue_counter.items()}
    return batch
