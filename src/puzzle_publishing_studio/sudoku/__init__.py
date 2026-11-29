"""Sudoku puzzle generation, solving, and export."""

from puzzle_publishing_studio.sudoku.batch import BatchConfig, BatchResult, BatchStats, generate_batch
from puzzle_publishing_studio.sudoku.export import export_batch_to_json
from puzzle_publishing_studio.sudoku.fingerprints import (
    canonical_fingerprint,
    exact_fingerprint,
)
from puzzle_publishing_studio.sudoku.generator import PuzzleResult, generate_puzzle, generate_solution
from puzzle_publishing_studio.sudoku.grid import Grid, clue_count, copy_grid, empty_grid
from puzzle_publishing_studio.sudoku.store import FingerprintStore
from puzzle_publishing_studio.sudoku.inventory import load_batch_from_json, slice_batch
from puzzle_publishing_studio.sudoku.stress import run_stress_test, write_stress_report

__all__ = [
    "BatchConfig",
    "BatchResult",
    "BatchStats",
    "FingerprintStore",
    "Grid",
    "PuzzleResult",
    "canonical_fingerprint",
    "clue_count",
    "copy_grid",
    "empty_grid",
    "exact_fingerprint",
    "export_batch_to_json",
    "generate_batch",
    "generate_puzzle",
    "generate_solution",
    "load_batch_from_json",
    "run_stress_test",
    "slice_batch",
    "write_stress_report",
]
