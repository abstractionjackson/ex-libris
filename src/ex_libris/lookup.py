"""Open Library API integration for book title/author validation."""

from dataclasses import dataclass
from typing import Any

import httpx

from ex_libris.exceptions import BookLookupError

_SEARCH_URL = "https://openlibrary.org/search.json"
_WORK_BASE_URL = "https://openlibrary.org"


@dataclass
class BookLookupResult:
    """A book record returned from an external catalog search."""

    title: str
    author: str
    isbn: str | None
    url: str


def lookup_book(title: str, author: str, timeout: float = 10.0) -> list[BookLookupResult]:
    """Search Open Library for books matching the given title and author.

    Args:
        title: Book title to search for.
        author: Author name to search for.
        timeout: HTTP request timeout in seconds.

    Returns:
        A list of matching :class:`BookLookupResult` instances ordered by
        Open Library's relevance ranking (best match first).

    Raises:
        BookLookupError: If the request fails due to a network or HTTP error.
    """
    params: dict[str, Any] = {
        "title": title,
        "author": author,
        "language": "eng",
        "fields": "key,title,author_name,isbn,first_publish_year",
        "limit": 5,
    }

    try:
        response = httpx.get(_SEARCH_URL, params=params, timeout=timeout)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise BookLookupError(f"Could not reach Open Library: {exc}") from exc

    data: dict[str, Any] = response.json()
    docs: list[dict[str, Any]] = data.get("docs", [])

    results: list[BookLookupResult] = []
    for doc in docs:
        key: str = doc.get("key", "")
        url = f"{_WORK_BASE_URL}{key}" if key else _WORK_BASE_URL
        author_names: list[str] = doc.get("author_name", [])
        isbns: list[str] = doc.get("isbn", [])

        results.append(
            BookLookupResult(
                title=doc.get("title", title),
                author=", ".join(author_names) if author_names else author,
                isbn=isbns[0] if isbns else None,
                url=url,
            )
        )

    return results
