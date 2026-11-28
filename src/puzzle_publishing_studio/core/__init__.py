"""Shared core types and exceptions for all puzzle modules."""

from puzzle_publishing_studio.core.exceptions import (
    GenerationError,
    GenerationLimitExceeded,
    PuzzleValidationError,
)

__all__ = [
    "GenerationError",
    "GenerationLimitExceeded",
    "PuzzleValidationError",
]
