"""Tests for the Open Library lookup module."""

from unittest.mock import MagicMock

import httpx
import pytest

from ex_libris.exceptions import BookLookupError
from ex_libris.lookup import BookLookupResult, lookup_book


def _make_response(docs: list[dict[object, object]], status_code: int = 200) -> MagicMock:
    """Build a mock httpx.Response."""
    mock = MagicMock(spec=httpx.Response)
    mock.status_code = status_code
    mock.json.return_value = {"numFound": len(docs), "docs": docs}
    mock.raise_for_status.return_value = None
    return mock


def _make_error_response(status_code: int = 500) -> MagicMock:
    mock = MagicMock(spec=httpx.Response)
    mock.status_code = status_code
    mock.raise_for_status.side_effect = httpx.HTTPStatusError(
        "Server Error",
        request=MagicMock(),
        response=mock,
    )
    return mock


class TestLookupBook:
    """Tests for lookup_book()."""

    def test_returns_results_for_matching_book(self, mocker: MagicMock) -> None:
        """Should return a list of BookLookupResult on success."""
        doc = {
            "key": "/works/OL123W",
            "title": "The Great Gatsby",
            "author_name": ["F. Scott Fitzgerald"],
            "isbn": ["9780743273565"],
            "first_publish_year": 1925,
        }
        mocker.patch("httpx.get", return_value=_make_response([doc]))

        results = lookup_book("The Great Gatsby", "Fitzgerald")

        assert len(results) == 1
        result = results[0]
        assert isinstance(result, BookLookupResult)
        assert result.title == "The Great Gatsby"
        assert result.author == "F. Scott Fitzgerald"
        assert result.isbn == "9780743273565"
        assert result.url == "https://openlibrary.org/works/OL123W"

    def test_returns_empty_list_when_no_docs(self, mocker: MagicMock) -> None:
        """Should return an empty list when Open Library finds no matches."""
        mocker.patch("httpx.get", return_value=_make_response([]))
        results = lookup_book("Nonexistent Book XYZ", "Unknown Author")
        assert results == []

    def test_handles_missing_optional_fields(self, mocker: MagicMock) -> None:
        """Should handle docs that are missing isbn, author_name, or key."""
        doc: dict[str, object] = {"title": "Bare Book"}
        mocker.patch("httpx.get", return_value=_make_response([doc]))

        results = lookup_book("Bare Book", "Someone")

        assert len(results) == 1
        assert results[0].isbn is None
        assert results[0].author == "Someone"  # falls back to provided author
        assert results[0].url == "https://openlibrary.org"

    def test_returns_multiple_results(self, mocker: MagicMock) -> None:
        """Should return all docs returned by the API, up to the limit."""
        docs = [
            {"key": f"/works/OL{i}W", "title": f"Book {i}", "author_name": ["Author"]}
            for i in range(3)
        ]
        mocker.patch("httpx.get", return_value=_make_response(docs))

        results = lookup_book("Book", "Author")
        assert len(results) == 3

    def test_raises_book_lookup_error_on_network_failure(self, mocker: MagicMock) -> None:
        """Should raise BookLookupError when the HTTP request itself fails."""
        mocker.patch(
            "httpx.get",
            side_effect=httpx.ConnectError("Connection refused"),
        )
        with pytest.raises(BookLookupError, match="Could not reach Open Library"):
            lookup_book("Any Title", "Any Author")

    def test_raises_book_lookup_error_on_http_error(self, mocker: MagicMock) -> None:
        """Should raise BookLookupError on non-2xx HTTP responses."""
        mocker.patch("httpx.get", return_value=_make_error_response(500))
        with pytest.raises(BookLookupError, match="Could not reach Open Library"):
            lookup_book("Any Title", "Any Author")

    def test_passes_title_and_author_as_params(self, mocker: MagicMock) -> None:
        """Should forward title, author, and language=eng to the API query parameters."""
        mock_get = mocker.patch("httpx.get", return_value=_make_response([]))

        lookup_book("Dune", "Frank Herbert")

        call_kwargs = mock_get.call_args
        params = call_kwargs.kwargs["params"]
        assert params["title"] == "Dune"
        assert params["author"] == "Frank Herbert"
        assert params["language"] == "eng"
