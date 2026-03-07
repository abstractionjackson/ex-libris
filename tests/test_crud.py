"""Tests for CRUD operations."""

from ex_libris.crud import add_book, get_book, list_books, remove_book, search_books, set_status
from ex_libris.models import ReadingStatus


def test_add_book(session):
    book = add_book(session, title="Dune", author="Frank Herbert")
    assert book.id is not None
    assert book.title == "Dune"
    assert book.status == ReadingStatus.TO_READ
    assert book.open_library_url is None


def test_add_book_with_open_library_url(session):
    url = "https://openlibrary.org/works/OL102749W"
    book = add_book(session, title="Dune", author="Frank Herbert", open_library_url=url)
    assert book.open_library_url == url


def test_get_book(session):
    add_book(session, title="Dune", author="Frank Herbert")
    book = get_book(session, title="Dune", author="Frank Herbert")
    assert book is not None
    assert book.title == "Dune"


def test_get_book_not_found(session):
    result = get_book(session, title="Unknown", author="Nobody")
    assert result is None


def test_get_book_requires_author_match(session):
    add_book(session, title="Dune", author="Frank Herbert")
    result = get_book(session, title="Dune", author="Wrong Author")
    assert result is None


def test_list_books(session):
    add_book(session, title="Dune", author="Frank Herbert")
    add_book(session, title="Foundation", author="Isaac Asimov")
    books = list_books(session)
    assert len(books) == 2


def test_search_books(session):
    add_book(session, title="Dune", author="Frank Herbert")
    add_book(session, title="Foundation", author="Isaac Asimov")
    results = search_books(session, "Herbert")
    assert len(results) == 1
    assert results[0].title == "Dune"


def test_set_status(session):
    add_book(session, title="Dune", author="Frank Herbert")
    book = set_status(session, title="Dune", status=ReadingStatus.READ)
    assert book is not None
    assert book.status == ReadingStatus.READ


def test_set_status_not_found(session):
    result = set_status(session, title="Unknown", status=ReadingStatus.READ)
    assert result is None


def test_remove_book(session):
    add_book(session, title="Dune", author="Frank Herbert")
    deleted = remove_book(session, title="Dune")
    assert deleted is True
    assert list_books(session) == []


def test_remove_book_not_found(session):
    result = remove_book(session, title="Ghost Book")
    assert result is False
