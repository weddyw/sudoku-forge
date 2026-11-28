"""Batch generation of easy Sudoku puzzles with deduplication."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime, timezone

from puzzle_publishing_studio.core.exceptions import (
    GenerationError,
    GenerationLimitExceeded,
)
from puzzle_publishing_studio.sudoku.generator import PuzzleResult, generate_puzzle
from puzzle_publishing_studio.sudoku.grid import grid_fingerprint


@dataclass
class BatchConfig:
    """Configuration for a puzzle generation batch."""

    quantity: int = 10
    seed: int | None = None
    target_clues: int = 36
    min_clues: int = 30
    max_puzzle_attempts: int = 100
    max_removal_attempts: int = 200

    def __post_init__(self) -> None:
        if self.quantity < 1:
            raise ValueError("quantity must be >= 1")
        if self.max_puzzle_attempts < 1:
            raise ValueError("max_puzzle_attempts must be >= 1")


@dataclass
class BatchResult:
    """Outcome of a batch generation run."""

    config: BatchConfig
    puzzles: list[PuzzleResult] = field(default_factory=list)
    seed_used: int = 0
    generated_at: str = ""
    attempts: int = 0

    @property
    def count(self) -> int:
        return len(self.puzzles)


def generate_batch(config: BatchConfig | None = None) -> BatchResult:
    """Generate a batch of unique easy Sudoku puzzles.

    Exact duplicate puzzles (identical clue layouts) are rejected. Each
    accepted puzzle is validated for uniqueness and logical solvability.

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
    seen: set[str] = set()
    attempts = 0

    while batch.count < config.quantity:
        attempts += 1
        if attempts > config.max_puzzle_attempts:
            raise GenerationLimitExceeded(
                f"Could only generate {batch.count}/{config.quantity} unique "
                f"easy puzzles after {attempts - 1} attempts "
                f"(limit={config.max_puzzle_attempts})"
            )
        try:
            result = generate_puzzle(
                rng,
                target_clues=config.target_clues,
                min_clues=config.min_clues,
                max_removal_attempts=config.max_removal_attempts,
            )
        except GenerationError:
            continue

        fingerprint = grid_fingerprint(result.puzzle)
        if fingerprint in seen:
            continue
        if not result.is_valid:
            continue

        seen.add(fingerprint)
        batch.puzzles.append(result)

    batch.attempts = attempts
    return batch
