"""Shared exception hierarchy for puzzle generation."""


class GenerationError(Exception):
    """Base error for puzzle generation failures."""


class GenerationLimitExceeded(GenerationError):
    """Raised when generation exceeds the configured attempt limit."""


class PuzzleValidationError(GenerationError):
    """Raised when a generated puzzle fails validation checks."""
