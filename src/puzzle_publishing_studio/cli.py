"""Command-line interface for Puzzle Publishing Studio (Phase 1: Sudoku)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from puzzle_publishing_studio import __version__
from puzzle_publishing_studio.core.exceptions import GenerationError
from puzzle_publishing_studio.sudoku.batch import BatchConfig, generate_batch
from puzzle_publishing_studio.sudoku.export import export_batch_to_json


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pps-sudoku",
        description=(
            "Puzzle Publishing Studio — generate easy, uniquely solvable "
            "Sudoku puzzles for print-ready books (Phase 1)."
        ),
    )
    parser.add_argument(
        "--quantity",
        "-n",
        type=int,
        default=10,
        help="Number of puzzles to generate (default: 10)",
    )
    parser.add_argument(
        "--seed",
        "-s",
        type=int,
        default=None,
        help="Random seed for reproducible batches",
    )
    parser.add_argument(
        "--target-clues",
        type=int,
        default=36,
        help="Preferred clue count after removals (default: 36)",
    )
    parser.add_argument(
        "--min-clues",
        type=int,
        default=30,
        help="Hard floor on clues retained (default: 30)",
    )
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=100,
        help="Max generation attempts for the whole batch (default: 100)",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=Path("output/sudoku_batch.json"),
        help="JSON output path (default: output/sudoku_batch.json)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        config = BatchConfig(
            quantity=args.quantity,
            seed=args.seed,
            target_clues=args.target_clues,
            min_clues=args.min_clues,
            max_puzzle_attempts=args.max_attempts,
        )
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    try:
        batch = generate_batch(config)
    except GenerationError as exc:
        print(f"Generation failed: {exc}", file=sys.stderr)
        return 1

    path = export_batch_to_json(batch, args.output)
    print(
        f"Generated {batch.count} easy Sudoku puzzle(s) "
        f"(seed={batch.seed_used}, attempts={batch.attempts})"
    )
    print(f"Wrote {path}")
    for item in batch.puzzles:
        status = "OK" if item.is_valid else "FAIL"
        print(f"  #{batch.puzzles.index(item) + 1}: clues={item.clue_count} [{status}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
