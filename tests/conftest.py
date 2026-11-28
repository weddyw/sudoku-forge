"""Shared pytest fixtures for Sudoku engine tests."""

from __future__ import annotations

import random

import pytest

from puzzle_publishing_studio.sudoku.generator import generate_solution
from puzzle_publishing_studio.sudoku.grid import Grid


@pytest.fixture
def rng() -> random.Random:
    return random.Random(42)


@pytest.fixture
def solution(rng: random.Random) -> Grid:
    return generate_solution(rng)
