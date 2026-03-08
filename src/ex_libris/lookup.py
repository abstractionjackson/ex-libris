"""Open Library API integration for book title/author validation."""

import re
from dataclasses import dataclass
from typing import Any

import httpx

from ex_libris.exceptions import BookLookupError

_SEARCH_URL = "https://openlibrary.org/search.json"
_WORK_BASE_URL = "https://openlibrary.org"
_COVER_BASE_URL = "https://covers.openlibrary.org/b"

# Matches https://openlibrary.org/works/OL<digits>W  (optional /slug and ?query)
_WORK_URL_RE = re.compile(r"^https://openlibrary\.org/works/OL\d+W(/[^?#\s]*)?(\?[^\s#]*)?$")
_WORK_KEY_RE = re.compile(r"/works/(OL\d+W)")


@dataclass
class BookLookupResult:
    """A book record returned from an external catalog search."""

    title: str
    author: str
    isbn: str | None
    url: str
    cover_image_url: str | None = None


@dataclass
class WorkDetails:
    """Canonical book data fetched from an Open Library work record."""

    title: str
    author: str
    isbn: str | None
    published_year: int | None
    page_count: int | None
    url: str
    cover_image_url: str | None = None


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
        "fields": "key,title,author_name,isbn,first_publish_year,cover_i",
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
        isbn = isbns[0] if isbns else None

        cover_i = doc.get("cover_i")
        if cover_i:
            cover_image_url: str | None = f"{_COVER_BASE_URL}/id/{cover_i}-M.jpg"
        elif isbn:
            cover_image_url = f"{_COVER_BASE_URL}/isbn/{isbn}-M.jpg"
        else:
            cover_image_url = None

        results.append(
            BookLookupResult(
                title=doc.get("title", title),
                author=", ".join(author_names) if author_names else author,
                isbn=isbn,
                url=url,
                cover_image_url=cover_image_url,
            )
        )

    return results


def validate_open_library_url(url: str, timeout: float = 10.0) -> str:
    """Confirm that a URL is a valid, reachable Open Library work.

    Args:
        url: URL to validate.
        timeout: HTTP request timeout in seconds.

    Returns:
        The validated URL (unchanged).

    Raises:
        BookLookupError: If the URL format is wrong or the work cannot be reached.
    """
    if not _WORK_URL_RE.match(url):
        raise BookLookupError(
            f"'{url}' is not a valid Open Library works URL. "
            "Expected format: https://openlibrary.org/works/OL<number>W"
        )

    try:
        response = httpx.head(url, timeout=timeout, follow_redirects=True)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise BookLookupError(f"Could not verify Open Library URL: {exc}") from exc

    return url


def fetch_work_details(url: str, timeout: float = 10.0) -> WorkDetails:
    """Fetch canonical book data from an Open Library work record.

    Makes up to three requests:
    1. The work JSON (title + author refs).
    2. One author JSON per author ref (to resolve display names).
    3. The search API keyed by work ID (isbn, first_publish_year, number_of_pages_median).

    Requests 2 and 3 are best-effort; failures degrade gracefully.

    Args:
        url: A validated Open Library works URL.
        timeout: HTTP request timeout in seconds.

    Returns:
        A :class:`WorkDetails` instance populated from the OL record.

    Raises:
        BookLookupError: If the work JSON cannot be fetched, or the work key
            cannot be parsed from the URL.
    """
    key_match = _WORK_KEY_RE.search(url)
    if not key_match:
        raise BookLookupError(f"Cannot extract work key from URL: {url}")
    work_key = key_match.group(1)  # e.g. "OL7990014W"
    canonical_url = f"{_WORK_BASE_URL}/works/{work_key}"

    # 1. Fetch the work record.
    try:
        work_resp = httpx.get(f"{canonical_url}.json", timeout=timeout)
        work_resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise BookLookupError(f"Could not fetch work details: {exc}") from exc

    work_data: dict[str, Any] = work_resp.json()
    title: str = work_data.get("title", "")

    # Build cover URL from the work's cover IDs (best-effort).
    cover_ids: list[int] = work_data.get("covers", [])
    cover_image_url: str | None = (
        f"{_COVER_BASE_URL}/id/{cover_ids[0]}-M.jpg" if cover_ids else None
    )

    # 2. Resolve author display names.
    author_refs: list[dict[str, Any]] = work_data.get("authors", [])
    author_names: list[str] = []
    for ref in author_refs:
        author_key: str = ref.get("author", {}).get("key", "")
        if not author_key:
            continue
        try:
            author_resp = httpx.get(
                f"{_WORK_BASE_URL}{author_key}.json", timeout=timeout
            )
            author_resp.raise_for_status()
            name: str = author_resp.json().get("name", "")
            if name:
                author_names.append(name)
        except httpx.HTTPError:
            pass  # degraded gracefully; skip this author
    author = ", ".join(author_names)

    # 3. Fetch supplemental metadata from the search API.
    isbn: str | None = None
    published_year: int | None = None
    page_count: int | None = None
    try:
        search_resp = httpx.get(
            _SEARCH_URL,
            params={
                "q": f"key:/works/{work_key}",
                "fields": "isbn,first_publish_year,number_of_pages_median",
                "limit": 1,
            },
            timeout=timeout,
        )
        search_resp.raise_for_status()
        docs: list[dict[str, Any]] = search_resp.json().get("docs", [])
        if docs:
            doc = docs[0]
            isbns: list[str] = doc.get("isbn", [])
            isbn = isbns[0] if isbns else None
            published_year = doc.get("first_publish_year")
            page_count = doc.get("number_of_pages_median")
    except httpx.HTTPError:
        pass  # supplemental data is best-effort

    return WorkDetails(
        title=title,
        author=author,
        isbn=isbn,
        published_year=published_year,
        page_count=page_count,
        url=canonical_url,
        cover_image_url=cover_image_url,
    )
