"""Tests for JSON export."""

from __future__ import annotations

import json
from pathlib import Path

from puzzle_publishing_studio.sudoku.batch import BatchConfig, generate_batch
from puzzle_publishing_studio.sudoku.export import batch_to_dict, export_batch_to_json


def test_batch_to_dict_structure(tmp_path: Path) -> None:
    batch = generate_batch(
        BatchConfig(
            quantity=2,
            seed=11,
            target_clues=40,
            fingerprint_db=tmp_path / "e.sqlite3",
            persist_fingerprints=False,
            check_persistent_store=False,
        )
    )
    payload = batch_to_dict(batch)
    assert payload["metadata"]["puzzle_type"] == "sudoku"
    assert payload["metadata"]["difficulty"] == "easy"
    assert payload["metadata"]["quantity_generated"] == 2
    assert payload["metadata"]["seed"] == 11
    assert "stats" in payload["metadata"]
    assert len(payload["puzzles"]) == 2
    first = payload["puzzles"][0]
    assert first["id"] == 1
    assert len(first["puzzle"]) == 9
    assert len(first["solution"]) == 9
    assert "clue_count" in first
    assert "logical_stats" in first
    assert "exact_fingerprint" in first
    assert first["validation"]["accepted"] is True


def test_export_writes_json_file(tmp_path: Path) -> None:
    batch = generate_batch(
        BatchConfig(
            quantity=1,
            seed=3,
            target_clues=42,
            fingerprint_db=tmp_path / "e2.sqlite3",
            persist_fingerprints=False,
            check_persistent_store=False,
        )
    )
    path = export_batch_to_json(batch, tmp_path / "out.json")
    assert path.exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["metadata"]["quantity_generated"] == 1
    assert data["puzzles"][0]["validation"]["unique_solution"] is True
