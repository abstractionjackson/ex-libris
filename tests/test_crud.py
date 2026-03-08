"""Tests for CRUD operations."""

from ex_libris.crud import (
    add_book,
    get_book,
    get_or_create_author,
    list_books,
    remove_book,
    search_books,
    set_status,
)
from ex_libris.models import ReadingStatus


# ---------------------------------------------------------------------------
# get_or_create_author
# ---------------------------------------------------------------------------


def test_get_or_create_author_creates_new(session):
    author = get_or_create_author(session, last_name="Herbert", first_name="Frank")
    assert author.id is not None
    assert author.last_name == "Herbert"
    assert author.first_name == "Frank"
    assert author.middle_name is None


def test_get_or_create_author_returns_existing(session):
    a1 = get_or_create_author(session, last_name="Herbert", first_name="Frank")
    a2 = get_or_create_author(session, last_name="Herbert", first_name="Frank")
    assert a1.id == a2.id


def test_get_or_create_author_deduplicates_nulls(session):
    a1 = get_or_create_author(session, last_name="Asimov")
    a2 = get_or_create_author(session, last_name="Asimov")
    assert a1.id == a2.id


def test_get_or_create_author_distinguishes_by_first_name(session):
    a1 = get_or_create_author(session, last_name="Adams", first_name="Douglas")
    a2 = get_or_create_author(session, last_name="Adams", first_name="Richard")
    assert a1.id != a2.id


# ---------------------------------------------------------------------------
# add_book
# ---------------------------------------------------------------------------


def _add_dune(session):
    author = get_or_create_author(session, last_name="Herbert", first_name="Frank")
    return add_book(session, title="Dune", author_id=author.id)  # type: ignore[arg-type]


def test_add_book(session):
    book = _add_dune(session)
    assert book.id is not None
    assert book.title == "Dune"
    assert book.status == ReadingStatus.TO_READ
    assert book.open_library_url is None


def test_add_book_with_open_library_url(session):
    url = "https://openlibrary.org/works/OL102749W"
    author = get_or_create_author(session, last_name="Herbert", first_name="Frank")
    book = add_book(
        session, title="Dune", author_id=author.id, open_library_url=url  # type: ignore[arg-type]
    )
    assert book.open_library_url == url


def test_add_book_stores_published_year_and_page_count(session):
    author = get_or_create_author(session, last_name="Herbert", first_name="Frank")
    book = add_book(
        session,
        title="Dune",
        author_id=author.id,  # type: ignore[arg-type]
        published_year=1965,
        page_count=412,
    )
    assert book.published_year == 1965
    assert book.page_count == 412


# ---------------------------------------------------------------------------
# get_book
# ---------------------------------------------------------------------------


def test_get_book(session):
    _add_dune(session)
    book = get_book(session, title="Dune", author_name="Frank Herbert")
    assert book is not None
    assert book.title == "Dune"


def test_get_book_last_name_only(session):
    _add_dune(session)
    book = get_book(session, title="Dune", author_name="Herbert")
    assert book is not None


def test_get_book_not_found(session):
    result = get_book(session, title="Unknown", author_name="Nobody")
    assert result is None


def test_get_book_requires_author_match(session):
    _add_dune(session)
    result = get_book(session, title="Dune", author_name="Wrong Author")
    assert result is None


# ---------------------------------------------------------------------------
# list_books / search_books
# ---------------------------------------------------------------------------


def test_list_books(session):
    author_h = get_or_create_author(session, last_name="Herbert", first_name="Frank")
    author_a = get_or_create_author(session, last_name="Asimov", first_name="Isaac")
    add_book(session, title="Dune", author_id=author_h.id)  # type: ignore[arg-type]
    add_book(session, title="Foundation", author_id=author_a.id)  # type: ignore[arg-type]
    books = list_books(session)
    assert len(books) == 2


def test_search_books_by_author_last_name(session):
    author_h = get_or_create_author(session, last_name="Herbert", first_name="Frank")
    author_a = get_or_create_author(session, last_name="Asimov", first_name="Isaac")
    add_book(session, title="Dune", author_id=author_h.id)  # type: ignore[arg-type]
    add_book(session, title="Foundation", author_id=author_a.id)  # type: ignore[arg-type]
    results = search_books(session, "Herbert")
    assert len(results) == 1
    assert results[0].title == "Dune"


def test_search_books_by_title(session):
    author = get_or_create_author(session, last_name="Herbert", first_name="Frank")
    add_book(session, title="Dune", author_id=author.id)  # type: ignore[arg-type]
    results = search_books(session, "Dune")
    assert len(results) == 1


# ---------------------------------------------------------------------------
# set_status / remove_book
# ---------------------------------------------------------------------------


def test_set_status(session):
    book = _add_dune(session)
    updated = set_status(session, book_id=book.id, status=ReadingStatus.READ)  # type: ignore[arg-type]
    assert updated is not None
    assert updated.status == ReadingStatus.READ


def test_set_status_records_status_update(session):
    from sqlmodel import select

    from ex_libris.models import StatusUpdate

    book = _add_dune(session)
    set_status(session, book_id=book.id, status=ReadingStatus.READ)  # type: ignore[arg-type]
    updates = session.exec(select(StatusUpdate).where(StatusUpdate.book_id == book.id)).all()
    assert len(updates) == 1
    assert updates[0].before == ReadingStatus.TO_READ
    assert updates[0].after == ReadingStatus.READ


def test_set_status_no_duplicate_update_when_unchanged(session):
    from sqlmodel import select

    from ex_libris.models import StatusUpdate

    book = _add_dune(session)
    set_status(session, book_id=book.id, status=ReadingStatus.TO_READ)  # type: ignore[arg-type]
    updates = session.exec(select(StatusUpdate).where(StatusUpdate.book_id == book.id)).all()
    assert len(updates) == 0


def test_set_status_not_found(session):
    result = set_status(session, book_id=9999, status=ReadingStatus.READ)
    assert result is None


def test_remove_book(session):
    book = _add_dune(session)
    deleted = remove_book(session, book_id=book.id)
    assert deleted is True
    assert list_books(session) == []


def test_remove_book_not_found(session):
    result = remove_book(session, book_id=99999)
    assert result is False

