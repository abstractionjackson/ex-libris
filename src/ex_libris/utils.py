"""Shared utility functions for ex-libris."""

from typing import Optional

from nameparser import HumanName


def parse_author_name(full_name: str) -> tuple[str, Optional[str], Optional[str]]:
    """Parse a full author name into (last_name, first_name, middle_name).

    Handles common formats: "First Last", "First Middle Last",
    "Last, First", and single-token names.

    Args:
        full_name: Full author name as returned by Open Library or entered by user.

    Returns:
        A tuple of ``(last_name, first_name, middle_name)``. ``last_name`` is
        always non-empty (falls back to the raw input if parsing yields nothing).
        ``first_name`` and ``middle_name`` are ``None`` when absent.
    """
    name = HumanName(full_name.strip())
    if name.last:
        last = name.last.strip()
        first: Optional[str] = name.first.strip() or None
        middle: Optional[str] = name.middle.strip() or None
    else:
        # Single-token input (e.g. "Asimov") — treat the whole string as last name.
        last = full_name.strip()
        first = None
        middle = None
    return last, first, middle


def format_author_name(
    last_name: str,
    first_name: Optional[str] = None,
    middle_name: Optional[str] = None,
) -> str:
    """Format author name components into a display-friendly string.

    Returns names in "First [Middle] Last" order.

    Args:
        last_name: Author's family name.
        first_name: Author's given name, if known.
        middle_name: Author's middle name or initial, if known.

    Returns:
        A single formatted string, e.g. ``"Mary Wollstonecraft Shelley"``.
    """
    parts = [p for p in (first_name, middle_name, last_name) if p]
    return " ".join(parts)
