"""Tests for the CLI commands."""

from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner

from ex_libris.cli import app
from ex_libris.exceptions import BookLookupError
from ex_libris.lookup import BookLookupResult, WorkDetails
from ex_libris.models import Book, ReadingStatus

runner = CliRunner()

_FAKE_RESULT = BookLookupResult(
    title="Dune",
    author="Frank Herbert",
    isbn="9780441013593",
    url="https://openlibrary.org/works/OL102749W",
)

_FAKE_WORK = WorkDetails(
    title="Dune",
    author="Frank Herbert",
    isbn="9780441013593",
    published_year=1965,
    page_count=412,
    url="https://openlibrary.org/works/OL102749W",
)


@pytest.fixture(autouse=True)
def mock_db(mocker: MagicMock) -> None:
    """Prevent real DB I/O in all CLI tests."""
    mocker.patch("ex_libris.cli.init_db")


class TestAddCommand:
    """Tests for `ex-libris add` with lookup validation."""

    def _patch_add_flow(self, mocker: MagicMock, **work_overrides: object) -> MagicMock:
        """Patch the three collaborators common to every add-flow test."""
        work = WorkDetails(
            title=str(work_overrides.get("title", _FAKE_WORK.title)),
            author=str(work_overrides.get("author", _FAKE_WORK.author)),
            isbn=work_overrides.get("isbn", _FAKE_WORK.isbn),  # type: ignore[arg-type]
            published_year=work_overrides.get("published_year", _FAKE_WORK.published_year),  # type: ignore[arg-type]
            page_count=work_overrides.get("page_count", _FAKE_WORK.page_count),  # type: ignore[arg-type]
            url=str(work_overrides.get("url", _FAKE_WORK.url)),
        )
        mocker.patch("ex_libris.cli.lookup_book", return_value=[_FAKE_RESULT])
        mocker.patch("ex_libris.cli.fetch_work_details", return_value=work)
        return mocker.patch("ex_libris.cli.add_book", return_value=_FAKE_RESULT)

    def test_add_confirmed_book(self, mocker: MagicMock) -> None:
        """Should add the book when lookup succeeds and user confirms."""
        mock_add = self._patch_add_flow(mocker)
        mocker.patch("ex_libris.cli.get_session")

        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")

        assert result.exit_code == 0
        assert "Best match" in result.output
        assert "https://openlibrary.org/works/OL102749W" in result.output
        assert "Added" in result.output
        mock_add.assert_called_once()

    def test_add_uses_ol_title_and_author(self, mocker: MagicMock) -> None:
        """Should store the canonical OL title/author, not the user-supplied strings."""
        mock_add = self._patch_add_flow(
            mocker,
            title="Frankenstein, or the Modern Prometheus",
            author="Mary Wollstonecraft Shelley",
        )
        mocker.patch("ex_libris.cli.get_session")

        runner.invoke(app, ["add", "Frankenstein", "--author", "Shelley"], input="y\n")

        _, kwargs = mock_add.call_args
        assert kwargs["title"] == "Frankenstein, or the Modern Prometheus"
        assert kwargs["author"] == "Mary Wollstonecraft Shelley"

    def test_add_stores_published_year_and_page_count(self, mocker: MagicMock) -> None:
        """Should pass published_year and page_count from OL work to add_book."""
        mock_add = self._patch_add_flow(mocker, published_year=1965, page_count=412)
        mocker.patch("ex_libris.cli.get_session")

        runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")

        _, kwargs = mock_add.call_args
        assert kwargs["published_year"] == 1965
        assert kwargs["page_count"] == 412

    def test_add_uses_isbn_from_ol_work(self, mocker: MagicMock) -> None:
        """Should use the ISBN resolved from the OL work record."""
        mock_add = self._patch_add_flow(mocker, isbn="9780441013593")
        mocker.patch("ex_libris.cli.get_session")

        runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")

        _, kwargs = mock_add.call_args
        assert kwargs["isbn"] == "9780441013593"

    def test_add_prefers_user_isbn_over_ol(self, mocker: MagicMock) -> None:
        """Should use --isbn from the user rather than the OL work isbn."""
        mock_add = self._patch_add_flow(mocker)
        mocker.patch("ex_libris.cli.get_session")

        runner.invoke(
            app,
            ["add", "Dune", "--author", "Frank Herbert", "--isbn", "0000000000"],
            input="y\n",
        )

        _, kwargs = mock_add.call_args
        assert kwargs["isbn"] == "0000000000"

    def test_add_aborted_when_user_declines(self, mocker: MagicMock) -> None:
        """Should abort without adding when the user answers 'n'."""
        mocker.patch("ex_libris.cli.lookup_book", return_value=[_FAKE_RESULT])
        mock_add = mocker.patch("ex_libris.cli.add_book")

        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="n\n")

        assert result.exit_code == 0
        assert "Aborted" in result.output
        mock_add.assert_not_called()

    def test_add_errors_when_no_results(self, mocker: MagicMock) -> None:
        """Should print an error and exit(1) when no books are found."""
        mocker.patch("ex_libris.cli.lookup_book", return_value=[])

        result = runner.invoke(
            app, ["add", "Nonexistent XYZ", "--author", "Nobody"], input=""
        )

        assert result.exit_code == 1
        assert "No results found" in result.output

    def test_add_errors_on_lookup_failure(self, mocker: MagicMock) -> None:
        """Should print a network error message and exit(1) when lookup raises."""
        mocker.patch(
            "ex_libris.cli.lookup_book",
            side_effect=BookLookupError("Could not reach Open Library: timeout"),
        )

        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"])

        assert result.exit_code == 1
        assert "Lookup failed" in result.output

    def test_add_errors_on_fetch_work_failure(self, mocker: MagicMock) -> None:
        """Should print an error and exit(1) when fetch_work_details raises."""
        mocker.patch("ex_libris.cli.lookup_book", return_value=[_FAKE_RESULT])
        mocker.patch(
            "ex_libris.cli.fetch_work_details",
            side_effect=BookLookupError("Could not fetch work details"),
        )

        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")

        assert result.exit_code == 1
        assert "Could not fetch work details" in result.output

    def test_add_shows_isbn_in_match_display(self, mocker: MagicMock) -> None:
        """Should display the ISBN in the match summary when present."""
        self._patch_add_flow(mocker)
        mocker.patch("ex_libris.cli.get_session")

        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")

        assert "9780441013593" in result.output

    def test_add_omits_isbn_line_when_not_in_result(self, mocker: MagicMock) -> None:
        """Should not display an ISBN line when the lookup result has none."""
        no_isbn = BookLookupResult(
            title="Dune",
            author="Frank Herbert",
            isbn=None,
            url="https://openlibrary.org/works/OL102749W",
        )
        mocker.patch("ex_libris.cli.lookup_book", return_value=[no_isbn])
        mocker.patch("ex_libris.cli.fetch_work_details", return_value=_FAKE_WORK)
        mocker.patch("ex_libris.cli.add_book", return_value=no_isbn)
        mocker.patch("ex_libris.cli.get_session")

        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")

        assert "ISBN" not in result.output

    def test_add_custom_url_accepted(self, mocker: MagicMock) -> None:
        """Should use the custom URL when the user pastes a valid Open Library work URL."""
        custom_url = "https://openlibrary.org/works/OL999W/Custom_Edition"
        mocker.patch("ex_libris.cli.lookup_book", return_value=[_FAKE_RESULT])
        mocker.patch("ex_libris.cli.validate_open_library_url", return_value=custom_url)
        mocker.patch("ex_libris.cli.fetch_work_details", return_value=_FAKE_WORK)
        mock_add = mocker.patch("ex_libris.cli.add_book", return_value=_FAKE_RESULT)
        mocker.patch("ex_libris.cli.get_session")

        result = runner.invoke(
            app,
            ["add", "Dune", "--author", "Frank Herbert"],
            input=f"{custom_url}\ny\n",
        )

        assert result.exit_code == 0
        assert "Custom record" in result.output
        _, kwargs = mock_add.call_args
        assert kwargs["open_library_url"] == custom_url

    def test_add_custom_url_aborted_at_confirm(self, mocker: MagicMock) -> None:
        """Should abort when the user declines the custom URL confirmation."""
        custom_url = "https://openlibrary.org/works/OL999W"
        mocker.patch("ex_libris.cli.lookup_book", return_value=[_FAKE_RESULT])
        mocker.patch("ex_libris.cli.validate_open_library_url", return_value=custom_url)
        mock_add = mocker.patch("ex_libris.cli.add_book")

        result = runner.invoke(
            app,
            ["add", "Dune", "--author", "Frank Herbert"],
            input=f"{custom_url}\nn\n",
        )

        assert result.exit_code == 0
        assert "Aborted" in result.output
        mock_add.assert_not_called()

    def test_add_custom_url_invalid_exits_1(self, mocker: MagicMock) -> None:
        """Should exit(1) when the custom URL fails validation."""
        mocker.patch("ex_libris.cli.lookup_book", return_value=[_FAKE_RESULT])
        mocker.patch(
            "ex_libris.cli.validate_open_library_url",
            side_effect=BookLookupError("not a valid Open Library works URL"),
        )
        mock_add = mocker.patch("ex_libris.cli.add_book")

        result = runner.invoke(
            app,
            ["add", "Dune", "--author", "Frank Herbert"],
            input="https://example.com/bad\n",
        )

        assert result.exit_code == 1
        assert "Invalid URL" in result.output
        mock_add.assert_not_called()


def _make_book(**kwargs: object) -> Book:
    """Build a Book instance for test assertions."""
    defaults: dict[str, object] = {
        "id": 1,
        "title": "Dune",
        "author": "Frank Herbert",
        "isbn": "9780441013593",
        "status": ReadingStatus.TO_READ,
        "rating": None,
        "notes": None,
        "tags": None,
        "open_library_url": "https://openlibrary.org/works/OL102749W",
        "published_year": 1965,
        "page_count": 412,
    }
    defaults.update(kwargs)
    return Book(**defaults)  # type: ignore[arg-type]


class TestViewCommand:
    """Tests for `ex-libris view`."""

    def test_view_renders_book_details(self, mocker: MagicMock) -> None:
        """Should render a detail table when the book is found."""
        book = _make_book()
        mocker.patch("ex_libris.cli.get_book", return_value=book)
        mocker.patch("ex_libris.cli.get_session")

        result = runner.invoke(app, ["view", "Dune", "--author", "Frank Herbert"])

        assert result.exit_code == 0
        assert "Dune" in result.output
        assert "Frank Herbert" in result.output
        assert "9780441013593" in result.output
        assert "https://openlibrary.org/works/OL102749W" in result.output

    def test_view_not_found_exits_1(self, mocker: MagicMock) -> None:
        """Should print an error and exit(1) when the book is not in the catalog."""
        mocker.patch("ex_libris.cli.get_book", return_value=None)
        mocker.patch("ex_libris.cli.get_session")

        result = runner.invoke(app, ["view", "Unknown", "--author", "Nobody"])

        assert result.exit_code == 1
        assert "Not found" in result.output

    def test_view_open_library_opens_browser(self, mocker: MagicMock) -> None:
        """Should call webbrowser.open with the stored URL when --open-library is passed."""
        book = _make_book()
        mocker.patch("ex_libris.cli.get_book", return_value=book)
        mocker.patch("ex_libris.cli.get_session")
        mock_browser = mocker.patch("ex_libris.cli.webbrowser.open")

        result = runner.invoke(
            app, ["view", "Dune", "--author", "Frank Herbert", "--open-library"]
        )

        assert result.exit_code == 0
        mock_browser.assert_called_once_with("https://openlibrary.org/works/OL102749W")
        assert "Opening" in result.output

    def test_view_open_library_no_url_exits_1(self, mocker: MagicMock) -> None:
        """Should exit(1) with a warning when --open-library but no URL is stored."""
        book = _make_book(open_library_url=None)
        mocker.patch("ex_libris.cli.get_book", return_value=book)
        mocker.patch("ex_libris.cli.get_session")
        mock_browser = mocker.patch("ex_libris.cli.webbrowser.open")

        result = runner.invoke(
            app, ["view", "Dune", "--author", "Frank Herbert", "--open-library"]
        )

        assert result.exit_code == 1
        mock_browser.assert_not_called()
        assert "No Open Library URL" in result.output
