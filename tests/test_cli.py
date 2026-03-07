"""Tests for the CLI commands."""

from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner

from ex_libris.cli import app
from ex_libris.exceptions import BookLookupError
from ex_libris.lookup import BookLookupResult
from ex_libris.models import Book, ReadingStatus

runner = CliRunner()

_FAKE_RESULT = BookLookupResult(
    title="Dune",
    author="Frank Herbert",
    isbn="9780441013593",
    url="https://openlibrary.org/works/OL102749W",
)


@pytest.fixture(autouse=True)
def mock_db(mocker: MagicMock) -> None:
    """Prevent real DB I/O in all CLI tests."""
    mocker.patch("ex_libris.cli.init_db")


class TestAddCommand:
    """Tests for `ex-libris add` with lookup validation."""

    def test_add_confirmed_book(self, mocker: MagicMock) -> None:
        """Should add the book when lookup succeeds and user confirms."""
        mocker.patch("ex_libris.cli.lookup_book", return_value=[_FAKE_RESULT])
        mock_add = mocker.patch("ex_libris.cli.add_book", return_value=_FAKE_RESULT)
        mocker.patch("ex_libris.cli.get_session")

        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")

        assert result.exit_code == 0
        assert "Best match" in result.output
        assert "https://openlibrary.org/works/OL102749W" in result.output
        assert "Added" in result.output
        mock_add.assert_called_once()

    def test_add_uses_isbn_from_lookup_when_not_provided(self, mocker: MagicMock) -> None:
        """Should use the ISBN from the lookup result when --isbn is omitted."""
        mocker.patch("ex_libris.cli.lookup_book", return_value=[_FAKE_RESULT])
        mock_add = mocker.patch("ex_libris.cli.add_book", return_value=_FAKE_RESULT)
        mocker.patch("ex_libris.cli.get_session")

        runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")

        _, kwargs = mock_add.call_args
        assert kwargs["isbn"] == "9780441013593"
        assert kwargs["open_library_url"] == "https://openlibrary.org/works/OL102749W"

    def test_add_prefers_user_isbn_over_lookup(self, mocker: MagicMock) -> None:
        """Should use --isbn from the user rather than the lookup result."""
        mocker.patch("ex_libris.cli.lookup_book", return_value=[_FAKE_RESULT])
        mock_add = mocker.patch("ex_libris.cli.add_book", return_value=_FAKE_RESULT)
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

    def test_add_shows_isbn_in_match_display(self, mocker: MagicMock) -> None:
        """Should display the ISBN in the match summary when present."""
        mocker.patch("ex_libris.cli.lookup_book", return_value=[_FAKE_RESULT])
        mocker.patch("ex_libris.cli.add_book", return_value=_FAKE_RESULT)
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
        mocker.patch("ex_libris.cli.add_book", return_value=no_isbn)
        mocker.patch("ex_libris.cli.get_session")

        result = runner.invoke(app, ["add", "Dune", "--author", "Frank Herbert"], input="y\n")

        assert "ISBN" not in result.output

    def test_add_custom_url_accepted(self, mocker: MagicMock) -> None:
        """Should use the custom URL when the user pastes a valid Open Library work URL."""
        custom_url = "https://openlibrary.org/works/OL999W/Custom_Edition"
        mocker.patch("ex_libris.cli.lookup_book", return_value=[_FAKE_RESULT])
        mocker.patch("ex_libris.cli.validate_open_library_url", return_value=custom_url)
        mock_add = mocker.patch("ex_libris.cli.add_book", return_value=_FAKE_RESULT)
        mocker.patch("ex_libris.cli.get_session")

        # Enter the custom URL at the choice prompt, then confirm it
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
