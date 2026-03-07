"""Domain-specific exceptions for ex-libris."""


class ExLibrisError(Exception):
    """Base exception for ex-libris."""


class BookLookupError(ExLibrisError):
    """Raised when a book lookup against an external catalog fails."""

    def __init__(self, message: str) -> None:
        """Initialize with a human-readable error message."""
        super().__init__(message)
