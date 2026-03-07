"""Tests for the Open Library lookup module."""

from unittest.mock import MagicMock

import httpx
import pytest

from ex_libris.exceptions import BookLookupError
from ex_libris.lookup import BookLookupResult, WorkDetails, fetch_work_details, lookup_book, validate_open_library_url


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


class TestValidateOpenLibraryUrl:
    """Tests for validate_open_library_url()."""

    _VALID_URL = "https://openlibrary.org/works/OL15507358W"
    _VALID_URL_WITH_SLUG = "https://openlibrary.org/works/OL15507358W/The_cloud_corporation"

    def _ok_head(self, mocker: MagicMock) -> MagicMock:
        mock = MagicMock(spec=httpx.Response)
        mock.raise_for_status.return_value = None
        return mocker.patch("httpx.head", return_value=mock)

    def test_returns_url_for_valid_bare_work(self, mocker: MagicMock) -> None:
        """Should return the URL unchanged when format and HTTP check pass."""
        self._ok_head(mocker)
        result = validate_open_library_url(self._VALID_URL)
        assert result == self._VALID_URL

    def test_returns_url_for_valid_work_with_slug(self, mocker: MagicMock) -> None:
        """Should accept URLs that include an optional slug after the work ID."""
        self._ok_head(mocker)
        result = validate_open_library_url(self._VALID_URL_WITH_SLUG)
        assert result == self._VALID_URL_WITH_SLUG

    def test_returns_url_for_valid_work_with_slug_and_query(self, mocker: MagicMock) -> None:
        """Should accept URLs that include a slug and a query string."""
        self._ok_head(mocker)
        url = "https://openlibrary.org/works/OL7990014W/The_Brief_Wondrous_Life_of_Oscar_Wao?edition=briefwondrouslif00diaz"
        result = validate_open_library_url(url)
        assert result == url

    def test_raises_on_bad_format(self, mocker: MagicMock) -> None:
        """Should raise BookLookupError immediately when the URL format is wrong."""
        mocker.patch("httpx.head")  # should never be called
        with pytest.raises(BookLookupError, match="not a valid Open Library works URL"):
            validate_open_library_url("https://example.com/not-open-library")

    def test_raises_on_missing_work_id(self, mocker: MagicMock) -> None:
        """Should raise when the URL lacks a proper OL work identifier."""
        mocker.patch("httpx.head")
        with pytest.raises(BookLookupError):
            validate_open_library_url("https://openlibrary.org/books/OL123M")

    def test_raises_on_http_error(self, mocker: MagicMock) -> None:
        """Should raise BookLookupError when the HEAD request fails."""
        mock = MagicMock(spec=httpx.Response)
        mock.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Not Found", request=MagicMock(), response=mock
        )
        mocker.patch("httpx.head", return_value=mock)
        with pytest.raises(BookLookupError, match="Could not verify"):
            validate_open_library_url(self._VALID_URL)

    def test_raises_on_network_error(self, mocker: MagicMock) -> None:
        """Should raise BookLookupError when the network is unreachable."""
        mocker.patch("httpx.head", side_effect=httpx.ConnectError("refused"))
        with pytest.raises(BookLookupError, match="Could not verify"):
            validate_open_library_url(self._VALID_URL)

    def test_head_called_with_follow_redirects(self, mocker: MagicMock) -> None:
        """Should follow redirects so slugged and bare work URLs both resolve."""
        mock_head = self._ok_head(mocker)
        validate_open_library_url(self._VALID_URL)
        _, kwargs = mock_head.call_args
        assert kwargs.get("follow_redirects") is True


class TestFetchWorkDetails:
    """Tests for fetch_work_details()."""

    _WORK_URL = "https://openlibrary.org/works/OL22098W"
    _WORK_KEY = "OL22098W"

    def _mock_get(
        self,
        mocker: MagicMock,
        work_data: dict[str, object],
        author_data: dict[str, object] | None = None,
        search_docs: list[dict[str, object]] | None = None,
    ) -> MagicMock:
        """Patch httpx.get with sequential side effects for the three API calls."""
        author_resp = MagicMock(spec=httpx.Response)
        author_resp.raise_for_status.return_value = None
        author_resp.json.return_value = author_data or {"name": "Test Author"}

        search_resp = MagicMock(spec=httpx.Response)
        search_resp.raise_for_status.return_value = None
        search_resp.json.return_value = {"docs": search_docs or []}

        work_resp = MagicMock(spec=httpx.Response)
        work_resp.raise_for_status.return_value = None
        work_resp.json.return_value = work_data

        return mocker.patch("httpx.get", side_effect=[work_resp, author_resp, search_resp])

    def test_returns_work_details_with_all_fields(self, mocker: MagicMock) -> None:
        """Should return a fully populated WorkDetails on success."""
        self._mock_get(
            mocker,
            work_data={
                "title": "Frankenstein, or the Modern Prometheus",
                "authors": [{"author": {"key": "/authors/OL22098A"}}],
            },
            author_data={"name": "Mary Wollstonecraft Shelley"},
            search_docs=[{"isbn": ["9780486282114"], "first_publish_year": 1818, "number_of_pages_median": 280}],
        )

        result = fetch_work_details(self._WORK_URL)

        assert isinstance(result, WorkDetails)
        assert result.title == "Frankenstein, or the Modern Prometheus"
        assert result.author == "Mary Wollstonecraft Shelley"
        assert result.isbn == "9780486282114"
        assert result.published_year == 1818
        assert result.page_count == 280
        assert result.url == "https://openlibrary.org/works/OL22098W"

    def test_resolves_multiple_authors(self, mocker: MagicMock) -> None:
        """Should join multiple resolved author names with a comma."""
        work_resp = MagicMock(spec=httpx.Response)
        work_resp.raise_for_status.return_value = None
        work_resp.json.return_value = {
            "title": "Good Omens",
            "authors": [
                {"author": {"key": "/authors/OL1A"}},
                {"author": {"key": "/authors/OL2A"}},
            ],
        }
        def make_author(name: str) -> MagicMock:
            r = MagicMock(spec=httpx.Response)
            r.raise_for_status.return_value = None
            r.json.return_value = {"name": name}
            return r
        search_resp = MagicMock(spec=httpx.Response)
        search_resp.raise_for_status.return_value = None
        search_resp.json.return_value = {"docs": []}

        mocker.patch(
            "httpx.get",
            side_effect=[work_resp, make_author("Terry Pratchett"), make_author("Neil Gaiman"), search_resp],
        )
        result = fetch_work_details(self._WORK_URL)
        assert result.author == "Terry Pratchett, Neil Gaiman"

    def test_gracefully_handles_failed_author_fetch(self, mocker: MagicMock) -> None:
        """Should skip authors whose fetch fails and not raise."""
        work_resp = MagicMock(spec=httpx.Response)
        work_resp.raise_for_status.return_value = None
        work_resp.json.return_value = {
            "title": "Some Book",
            "authors": [{"author": {"key": "/authors/OL1A"}}],
        }
        search_resp = MagicMock(spec=httpx.Response)
        search_resp.raise_for_status.return_value = None
        search_resp.json.return_value = {"docs": []}

        mocker.patch("httpx.get", side_effect=[work_resp, httpx.ConnectError("fail"), search_resp])

        result = fetch_work_details(self._WORK_URL)
        assert result.author == ""  # degraded gracefully

    def test_gracefully_handles_failed_search_fetch(self, mocker: MagicMock) -> None:
        """Should return partial WorkDetails when the supplemental search fails."""
        work_resp = MagicMock(spec=httpx.Response)
        work_resp.raise_for_status.return_value = None
        work_resp.json.return_value = {
            "title": "Dune",
            "authors": [{"author": {"key": "/authors/OL1A"}}],
        }
        author_resp = MagicMock(spec=httpx.Response)
        author_resp.raise_for_status.return_value = None
        author_resp.json.return_value = {"name": "Frank Herbert"}

        mocker.patch("httpx.get", side_effect=[work_resp, author_resp, httpx.ConnectError("fail")])

        result = fetch_work_details(self._WORK_URL)
        assert result.title == "Dune"
        assert result.author == "Frank Herbert"
        assert result.isbn is None
        assert result.published_year is None
        assert result.page_count is None

    def test_raises_when_work_fetch_fails(self, mocker: MagicMock) -> None:
        """Should raise BookLookupError when the primary work JSON request fails."""
        mocker.patch("httpx.get", side_effect=httpx.ConnectError("refused"))
        with pytest.raises(BookLookupError, match="Could not fetch work details"):
            fetch_work_details(self._WORK_URL)

    def test_raises_when_work_key_not_in_url(self, mocker: MagicMock) -> None:
        """Should raise BookLookupError when no work key can be parsed from the URL."""
        with pytest.raises(BookLookupError, match="Cannot extract work key"):
            fetch_work_details("https://openlibrary.org/")

    def test_strips_slug_and_query_from_canonical_url(self, mocker: MagicMock) -> None:
        """Canonical URL stored should be bare work URL, without slug or query string."""
        self._mock_get(mocker, work_data={"title": "T", "authors": []})
        url_with_slug = "https://openlibrary.org/works/OL22098W/Some_Slug?edition=abc"
        result = fetch_work_details(url_with_slug)
        assert result.url == "https://openlibrary.org/works/OL22098W"
