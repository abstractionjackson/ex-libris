"""HTTP client for the ex-libris REST API, used by the CLI."""

import os
from typing import Optional

import httpx

from ex_libris.api.schemas import (
    AuthorRead,
    BookRead,
    LookupResult,
    WorkDetailsRead,
)
from ex_libris.exceptions import ExLibrisError
from ex_libris.models import ReadingStatus

_DEFAULT_API_URL = "http://localhost:8000"


def _api_url() -> str:
    return os.environ.get("EX_LIBRIS_API_URL", _DEFAULT_API_URL).rstrip("/")


class ExLibrisClient:
    """Thin httpx wrapper around the ex-libris REST API.

    Reads the server base URL from the ``EX_LIBRIS_API_URL`` environment
    variable (default: ``http://localhost:8000``).
    """

    def __init__(self, base_url: Optional[str] = None, timeout: float = 10.0) -> None:
        self._base_url = (base_url or _api_url()).rstrip("/")
        self._timeout = timeout

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get(self, path: str, **params: object) -> httpx.Response:
        with httpx.Client(base_url=self._base_url, timeout=self._timeout) as client:
            resp = client.get(path, params={k: v for k, v in params.items() if v is not None})
        self._raise_for_status(resp)
        return resp

    def _post(self, path: str, json: dict) -> httpx.Response:  # type: ignore[type-arg]
        with httpx.Client(base_url=self._base_url, timeout=self._timeout) as client:
            resp = client.post(path, json=json)
        self._raise_for_status(resp)
        return resp

    def _patch(self, path: str, json: dict) -> httpx.Response:  # type: ignore[type-arg]
        with httpx.Client(base_url=self._base_url, timeout=self._timeout) as client:
            resp = client.patch(path, json=json)
        self._raise_for_status(resp)
        return resp

    def _delete(self, path: str) -> httpx.Response:
        with httpx.Client(base_url=self._base_url, timeout=self._timeout) as client:
            resp = client.delete(path)
        self._raise_for_status(resp)
        return resp

    @staticmethod
    def _raise_for_status(resp: httpx.Response) -> None:
        if resp.is_error:
            detail = resp.json().get("detail", resp.text) if resp.content else resp.text
            raise ExLibrisError(f"API error {resp.status_code}: {detail}")

    # ------------------------------------------------------------------
    # Lookup
    # ------------------------------------------------------------------

    def lookup_books(self, title: str, author: str) -> list[LookupResult]:
        """Search Open Library for books matching title and author."""
        resp = self._get("/lookup", title=title, author=author)
        return [LookupResult(**r) for r in resp.json()]

    def validate_url(self, url: str) -> str:
        """Validate an Open Library work URL; return the canonical URL string."""
        resp = self._post("/lookup/validate-url", json={"url": url})
        return str(resp.json()["url"])

    def get_work_details(self, url: str) -> WorkDetailsRead:
        """Fetch detailed metadata for an Open Library work URL."""
        resp = self._get("/lookup/work", url=url)
        return WorkDetailsRead(**resp.json())

    # ------------------------------------------------------------------
    # Books
    # ------------------------------------------------------------------

    def list_books(
        self,
        title: Optional[str] = None,
        author: Optional[str] = None,
    ) -> list[BookRead]:
        """Return books, optionally filtered by title and/or author."""
        resp = self._get("/books", title=title, author=author)
        return [BookRead(**b) for b in resp.json()]

    def search_books(self, query: str, min_score: int = 60) -> list[BookRead]:
        """Full-text fuzzy search across titles and author names."""
        resp = self._get("/books/search", q=query, min_score=min_score)
        return [BookRead(**b) for b in resp.json()]

    def create_book(
        self,
        title: str,
        author_name: str,
        isbn: Optional[str] = None,
        open_library_url: Optional[str] = None,
        cover_image_url: Optional[str] = None,
        published_year: Optional[int] = None,
        page_count: Optional[int] = None,
    ) -> BookRead:
        """Create a new book in the catalog."""
        payload: dict[str, object] = {
            "title": title,
            "author_name": author_name,
            "isbn": isbn,
            "open_library_url": open_library_url,
            "cover_image_url": cover_image_url,
            "published_year": published_year,
            "page_count": page_count,
        }
        resp = self._post("/books", json={k: v for k, v in payload.items() if v is not None})
        return BookRead(**resp.json())

    def get_book(self, book_id: int) -> BookRead:
        """Get a book by its database ID."""
        resp = self._get(f"/books/{book_id}")
        return BookRead(**resp.json())

    def find_books(
        self,
        title: Optional[str] = None,
        author: Optional[str] = None,
    ) -> list[BookRead]:
        """Find books by exact title and/or author last name."""
        return self.list_books(title=title, author=author)

    def update_status(self, book_id: int, status: ReadingStatus) -> BookRead:
        """Update the reading status of a book by ID."""
        resp = self._patch(f"/books/{book_id}/status", json={"status": status.value})
        return BookRead(**resp.json())

    def delete_book(self, book_id: int) -> None:
        """Remove a book from the catalog."""
        self._delete(f"/books/{book_id}")

    # ------------------------------------------------------------------
    # Authors
    # ------------------------------------------------------------------

    def list_authors(self) -> list[AuthorRead]:
        """Return all authors."""
        resp = self._get("/authors")
        return [AuthorRead(**a) for a in resp.json()]

    def get_author(self, author_id: int) -> AuthorRead:
        """Get a single author by ID."""
        resp = self._get(f"/authors/{author_id}")
        return AuthorRead(**resp.json())

    def get_author_books(self, author_id: int) -> list[BookRead]:
        """Return all books by a given author ID."""
        resp = self._get(f"/authors/{author_id}/books")
        return [BookRead(**b) for b in resp.json()]
