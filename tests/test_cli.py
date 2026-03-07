"""Tests for the CLI commands (HTTP client mocked)."""

from typing import Optional
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from ex_libris.api.schemas import AuthorRead, BookRead, LookupResult, WorkDetailsRead
from ex_libris.cli import app
from ex_libris.exceptions import ExLibrisError
from ex_libris.models import ReadingStatus

runner = CliRunner()

_OL_URL = "https://openlibrary.org/works/OL102749W"
_AUTHOR_READ = AuthorRead(
    id=1,
    last_name="Herbert",
    first_name="Frank",
    middle_name=None,
    display_name="Frank Herbert",
)
_LOOKUP_RESULT = LookupResult(
    title="Dune",
    author="Frank Herbert",
    isbn="9780441013593",
    url=_OL_URL,
)
_WORK = WorkDetailsRead(
    title="Dune",
    author="Frank Herbert",
    isbn="9780441013593",
    published_year=1965,
    page_count=412,
    url=_OL_URL,
)


def _make_book(**overrides: object) -> BookRead:
    defaults: dict[str, object] = {
        "id": 1,
        "title": "Dune",
        "author": _AUTHOR_READ,
        "isbn": "9780441013593",
        "status": ReadingStatus.TO_READ,
        "rating": None,
        "notes": None,
        "tags": None,
        "open_library_url": _OL_URL,
        "published_year": 1965,
        "page_count": 412,
    }
    defaults.update(overrides)
    return BookRead(**defaults)  # type: ignore[arg-type]


@pytest.fixture()
def mock_client(mocker: MagicMock) -> MagicMock:
    """Return a MagicMock injected as ExLibrisClient in cli module."""
    mock = MagicMock()
    mocker.patch("ex_libris.cli._client", return_value=mock)
    return mock


class TestAddCommand:
    """Tests for `ex-libris add` with HTTP client mocked."""

    def _setup_add_flow(
        self, mock_client: MagicMock, work: Optional[WorkDetailsRead] = None
    ) -> None:
        mock_client.lookup_books.return_value = [_LOOKUP_RESULT]
        mock_client.get_work_details.return_value = work or _WORK
        mock_client.create_book.return_value = _make_book()

    def test_add_confirmed_book(self, mock_client: MagicMock) -> None:
        self._setup_add_flow(mock_client)
        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")
        assert result.exit_code == 0
        assert "Best match" in result.output
        assert _OL_URL in result.output
        assert "Added" in result.output
        mock_client.create_book.assert_called_once()

    def test_add_uses_ol_title_and_author(self, mock_client: MagicMock) -> None:
        work = WorkDetailsRead(
            title="Frankenstein, or the Modern Prometheus",
            author="Mary Wollstonecraft Shelley",
            isbn=None,
            published_year=1818,
            page_count=280,
            url=_OL_URL,
        )
        self._setup_add_flow(mock_client, work=work)
        runner.invoke(app, ["add", "Frankenstein", "--author", "Shelley"], input="y\n")
        _, kwargs = mock_client.create_book.call_args
        assert kwargs["title"] == "Frankenstein, or the Modern Prometheus"
        assert kwargs["author_name"] == "Mary Wollstonecraft Shelley"

    def test_add_stores_published_year_and_page_count(self, mock_client: MagicMock) -> None:
        self._setup_add_flow(mock_client)
        runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")
        _, kwargs = mock_client.create_book.call_args
        assert kwargs["published_year"] == 1965
        assert kwargs["page_count"] == 412

    def test_add_prefers_user_isbn_over_ol(self, mock_client: MagicMock) -> None:
        self._setup_add_flow(mock_client)
        runner.invoke(
            app, ["add", "Dune", "--author", "Frank Herbert", "--isbn", "0000000000"], input="y\n"
        )
        _, kwargs = mock_client.create_book.call_args
        assert kwargs["isbn"] == "0000000000"

    def test_add_aborted_when_user_declines(self, mock_client: MagicMock) -> None:
        mock_client.lookup_books.return_value = [_LOOKUP_RESULT]
        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="n\n")
        assert result.exit_code == 0
        assert "Aborted" in result.output
        mock_client.create_book.assert_not_called()

    def test_add_errors_when_no_results(self, mock_client: MagicMock) -> None:
        mock_client.lookup_books.return_value = []
        result = runner.invoke(app, ["add", "XYZ", "--author", "Nobody"])
        assert result.exit_code == 1
        assert "No results found" in result.output

    def test_add_errors_on_lookup_failure(self, mock_client: MagicMock) -> None:
        mock_client.lookup_books.side_effect = ExLibrisError("API error 502: timeout")
        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"])
        assert result.exit_code == 1
        assert "Lookup failed" in result.output

    def test_add_errors_on_fetch_work_failure(self, mock_client: MagicMock) -> None:
        mock_client.lookup_books.return_value = [_LOOKUP_RESULT]
        mock_client.get_work_details.side_effect = ExLibrisError("API error 502: fetch failed")
        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")
        assert result.exit_code == 1
        assert "Could not fetch work details" in result.output

    def test_add_shows_isbn_in_match_display(self, mock_client: MagicMock) -> None:
        self._setup_add_flow(mock_client)
        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")
        assert "9780441013593" in result.output

    def test_add_omits_isbn_line_when_not_in_result(self, mock_client: MagicMock) -> None:
        no_isbn = LookupResult(title="Dune", author="Frank Herbert", isbn=None, url=_OL_URL)
        mock_client.lookup_books.return_value = [no_isbn]
        mock_client.get_work_details.return_value = _WORK
        mock_client.create_book.return_value = _make_book()
        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")
        assert "ISBN" not in result.output

    def test_add_custom_url_accepted(self, mock_client: MagicMock) -> None:
        custom_url = "https://openlibrary.org/works/OL999W/Custom_Edition"
        mock_client.lookup_books.return_value = [_LOOKUP_RESULT]
        mock_client.validate_url.return_value = custom_url
        mock_client.get_work_details.return_value = _WORK
        mock_client.create_book.return_value = _make_book()
        result = runner.invoke(
            app,
            ["add", "Dune", "--author", "Frank Herbert"],
            input=f"{custom_url}\ny\n",
        )
        assert result.exit_code == 0
        assert "Custom record" in result.output
        _, kwargs = mock_client.create_book.call_args
        assert kwargs["open_library_url"] == custom_url

    def test_add_custom_url_aborted_at_confirm(self, mock_client: MagicMock) -> None:
        custom_url = "https://openlibrary.org/works/OL999W"
        mock_client.lookup_books.return_value = [_LOOKUP_RESULT]
        mock_client.validate_url.return_value = custom_url
        result = runner.invoke(
            app,
            ["add", "Dune", "--author", "Frank Herbert"],
            input=f"{custom_url}\nn\n",
        )
        assert result.exit_code == 0
        assert "Aborted" in result.output
        mock_client.create_book.assert_not_called()

    def test_add_custom_url_invalid_exits_1(self, mock_client: MagicMock) -> None:
        mock_client.lookup_books.return_value = [_LOOKUP_RESULT]
        mock_client.validate_url.side_effect = ExLibrisError(
            "API error 400: not a valid Open Library works URL"
        )
        result = runner.invoke(
            app,
            ["add", "Dune", "--author", "Frank Herbert"],
            input="https://example.com/bad\n",
        )
        assert result.exit_code == 1
        assert "Invalid URL" in result.output
        mock_client.create_book.assert_not_called()


class TestViewCommand:
    """Tests for `ex-libris view`."""

    def test_view_renders_book_details(self, mock_client: MagicMock) -> None:
        mock_client.find_books.return_value = [_make_book()]
        result = runner.invoke(app, ["view", "Dune", "--author", "Frank Herbert"])
        assert result.exit_code == 0
        assert "Dune" in result.output
        assert "Frank Herbert" in result.output
        assert "9780441013593" in result.output
        assert _OL_URL in result.output

    def test_view_not_found_exits_1(self, mock_client: MagicMock) -> None:
        mock_client.find_books.return_value = []
        result = runner.invoke(app, ["view", "Unknown", "--author", "Nobody"])
        assert result.exit_code == 1
        assert "Not found" in result.output

    def test_view_open_library_opens_browser(self, mock_client: MagicMock, mocker) -> None:
        mock_client.find_books.return_value = [_make_book()]
        mock_browser = mocker.patch("ex_libris.cli.webbrowser.open")
        result = runner.invoke(
            app, ["view", "Dune", "--author", "Frank Herbert", "--open-library"]
        )
        assert result.exit_code == 0
        mock_browser.assert_called_once_with(_OL_URL)
        assert "Opening" in result.output

    def test_view_open_library_no_url_exits_1(self, mock_client: MagicMock, mocker) -> None:
        mock_client.find_books.return_value = [_make_book(open_library_url=None)]
        mock_browser = mocker.patch("ex_libris.cli.webbrowser.open")
        result = runner.invoke(
            app, ["view", "Dune", "--author", "Frank Herbert", "--open-library"]
        )
        assert result.exit_code == 1
        mock_browser.assert_not_called()
        assert "No Open Library URL" in result.output
