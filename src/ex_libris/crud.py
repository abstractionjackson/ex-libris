"""CRUD operations for the book catalog."""

from typing import Any, Optional, Sequence

from sqlmodel import Session, select

from ex_libris.models import Author, Book, ReadingStatus, StatusUpdate
from ex_libris.utils import parse_author_name


def get_or_create_author(
    session: Session,
    last_name: str,
    first_name: Optional[str] = None,
    middle_name: Optional[str] = None,
) -> Author:
    """Return an existing Author matching these name components, or create one.

    Uses ``IS NULL`` comparisons so that rows with ``None`` fields are
    distinguished correctly (SQLite treats ``NULL != NULL``).
    """
    statement = select(Author).where(Author.last_name == last_name)
    if first_name is None:
        statement = statement.where(Author.first_name.is_(None))  # type: ignore[union-attr]
    else:
        statement = statement.where(Author.first_name == first_name)
    if middle_name is None:
        statement = statement.where(Author.middle_name.is_(None))  # type: ignore[union-attr]
    else:
        statement = statement.where(Author.middle_name == middle_name)

    author = session.exec(statement).first()
    if author is None:
        author = Author(last_name=last_name, first_name=first_name, middle_name=middle_name)
        session.add(author)
        session.commit()
        session.refresh(author)
    return author


def add_book(
    session: Session,
    title: str,
    author_id: int,
    isbn: Optional[str] = None,
    open_library_url: Optional[str] = None,
    cover_image_url: Optional[str] = None,
    cover_filename: Optional[str] = None,
    published_year: Optional[int] = None,
    page_count: Optional[int] = None,
    category_id: Optional[int] = None,
    format: Optional[str] = None,
    status: Optional[ReadingStatus] = None,
) -> Book:
    """Add a new book to the catalog."""
    kwargs: dict[str, Any] = dict(
        title=title,
        author_id=author_id,
        isbn=isbn,
        open_library_url=open_library_url,
        cover_image_url=cover_image_url,
        cover_filename=cover_filename,
        published_year=published_year,
        page_count=page_count,
        category_id=category_id,
    )
    if format is not None:
        kwargs["format"] = format
    if status is not None:
        kwargs["status"] = status
    book = Book(**kwargs)
    session.add(book)
    session.commit()
    session.refresh(book)
    return book


def get_book(session: Session, title: str, author_name: str) -> Optional[Book]:
    """Fetch a single book by title and author last name.

    The ``author_name`` argument is parsed so callers can pass a full name
    (e.g. ``"Frank Herbert"``) or just a last name (``"Herbert"``).
    """
    last_name, _, _ = parse_author_name(author_name)
    statement = (
        select(Book)
        .join(Author, Book.author_id == Author.id, isouter=True)
        .where(Book.title == title, Author.last_name == last_name)
    )
    return session.exec(statement).first()


def list_books(session: Session) -> Sequence[Book]:
    """Return all books in the catalog."""
    return session.exec(select(Book)).all()


def search_books(session: Session, query: str) -> Sequence[Book]:
    """Search books by title or any author name component (case-insensitive)."""
    q = f"%{query.lower()}%"
    statement = (
        select(Book)
        .join(Author, Book.author_id == Author.id, isouter=True)
        .where(
            Book.title.ilike(q)  # type: ignore[union-attr]
            | Author.last_name.ilike(q)  # type: ignore[union-attr]
            | Author.first_name.ilike(q)  # type: ignore[union-attr]
            | Author.middle_name.ilike(q)  # type: ignore[union-attr]
        )
    )
    return session.exec(statement).all()


def set_status(session: Session, book_id: int, status: ReadingStatus) -> Optional[Book]:
    """Update the reading status of a book by ID, recording the change.

    Returns ``None`` if no book with *book_id* exists.  If the status is
    unchanged no ``StatusUpdate`` row is written.
    """
    book = session.get(Book, book_id)
    if book is None:
        return None
    if book.status != status:
        update = StatusUpdate(book_id=book_id, before=book.status, after=status)
        session.add(update)
        book.status = status
        session.add(book)
        session.commit()
        session.refresh(book)
    return book


def update_book(session: Session, book_id: int, fields: dict[str, Any]) -> Optional[Book]:
    """Partially update a book's fields. Returns updated book or None if not found.

    *fields* should only contain keys that were explicitly provided by the
    caller (use ``model_dump(exclude_unset=True)`` on the request body).
    """
    book = session.get(Book, book_id)
    if not book:
        return None
    for key, value in fields.items():
        setattr(book, key, value)
    session.add(book)
    session.commit()
    session.refresh(book)
    return book


def remove_book(session: Session, book_id: int) -> bool:
    """Remove a book by ID. Returns True if deleted, False if not found.

    Also deletes the author record if no other books reference it (orphan cleanup).
    StatusUpdates are removed automatically via the ORM cascade.
    """
    book = session.get(Book, book_id)
    if not book:
        return False
    author_id = book.author_id
    session.delete(book)
    session.flush()  # apply delete before checking author

    if author_id is not None:
        remaining = session.exec(
            select(Book).where(Book.author_id == author_id)
        ).first()
        if remaining is None:
            author = session.get(Author, author_id)
            if author:
                session.delete(author)

    session.commit()
    return True

